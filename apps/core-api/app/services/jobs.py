from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.models.events import EventRecord
from app.models.imports import PluginImportRequest, YouTubeImportRequest
from app.models.jobs import JobCreatedResponse, JobRecord, JobSource, JobStatus, JobType, JobUpdateRequest, WorkerJobPayload, WorkerTrackPayload
from app.services.dedup import DeduplicationService
from app.services.events import EventService
from app.services.filesystem import FileStore
from app.services.youtube_utils import is_playlist_url
from app.services.youtube_playlist import YouTubePlaylistExtractor


class JobService:
    def __init__(
        self,
        jobs_dir,
        store: FileStore,
        deduplication: DeduplicationService,
        events: EventService,
        claim_timeout_seconds: int,
    ) -> None:
        self.jobs_dir = jobs_dir
        self.store = store
        self.deduplication = deduplication
        self.events = events
        self.claim_timeout_seconds = claim_timeout_seconds
        self.logger = logging.getLogger("services.jobs")
        self.playlist_extractor = YouTubePlaylistExtractor()

    def _job_path(self, job_id: str):
        return self.jobs_dir / f"{job_id}.json"

    def _persist_job(self, job: JobRecord) -> None:
        self.store.write_json(self._job_path(job.id), job.model_dump(mode="json"))

    def get_job(self, job_id: str) -> JobRecord:
        path = self._job_path(job_id)
        if not path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        return JobRecord.model_validate(self.store.read_json(path))

    def list_jobs_for_user(self, user_id: str) -> list[JobRecord]:
        jobs: list[JobRecord] = []
        for path in sorted(self.jobs_dir.glob("*.json")):
            record = JobRecord.model_validate(self.store.read_json(path))
            if record.user_id == user_id:
                jobs.append(record)
        return jobs

    def claim_next_job(self) -> WorkerJobPayload | None:
        """Claim the next job for the worker.
        
        Worker only processes individual tracks (youtube_track jobs).
        Playlist parent jobs are never given to the worker - they are managed by core-api.
        """
        now = datetime.now(timezone.utc)
        stale_before = now - timedelta(seconds=self.claim_timeout_seconds)
        candidates: list[JobRecord] = []
        for path in sorted(self.jobs_dir.glob("*.json")):
            record = JobRecord.model_validate(self.store.read_json(path))
            
            # Only claim youtube_track jobs (individual videos)
            # Skip playlist parent jobs and plugin jobs
            if record.job_type != JobType.youtube_track:
                continue
            
            if record.status == JobStatus.pending:
                candidates.append(record)
                continue
            if record.status == JobStatus.processing and record.claimed_at and record.claimed_at <= stale_before:
                candidates.append(record)
        
        if not candidates:
            return None

        selected = sorted(candidates, key=lambda job: (job.created_at, job.id))[0]
        updated = selected.model_copy(
            update={
                "status": JobStatus.processing,
                "attempts": selected.attempts + 1,
                "claimed_at": now,
                "last_error": None,
                "updated_at": now,
            }
        )
        self._persist_job(updated)
        
        # Log parent information if this is a child job
        parent_info = {"parent_id": selected.parent_id} if selected.parent_id else {}
        self.logger.info(
            "Job claimed for worker",
            extra={"job_id": updated.id, "user_id": updated.user_id, "attempts": updated.attempts, **parent_info}
        )
        
        self.events.publish(
            EventRecord(
                type="job.claimed",
                payload={"job_id": updated.id, "user_id": updated.user_id, "attempts": updated.attempts},
            )
        )
        title = str(updated.payload.get("title") or updated.source_ref)
        return WorkerJobPayload(
            jobId=updated.id,
            userId=updated.user_id,
            track=WorkerTrackPayload(
                title=title,
                artist=updated.payload.get("artist"),
                album=updated.payload.get("album"),
                sourceUrl=updated.source_ref,
                fingerprint=updated.fingerprint,
            ),
        )

    def create_youtube_job(self, request: YouTubeImportRequest) -> JobCreatedResponse:
        # Check if it's a playlist URL
        if is_playlist_url(request.url):
            return self._create_youtube_playlist_jobs(request)
        else:
            return self._create_youtube_track_job(request)

    def _create_youtube_track_job(self, request: YouTubeImportRequest) -> JobCreatedResponse:
        """Create a single YouTube track job."""
        return self._create_job(
            user_id=request.user_id,
            source=JobSource.youtube,
            job_type=JobType.youtube_track,
            source_ref=request.url,
            plugin_name=None,
            payload=request.metadata,
        )

    def _create_youtube_playlist_jobs(self, request: YouTubeImportRequest) -> JobCreatedResponse:
        """Create a parent playlist job and child track jobs.
        
        Args:
            request: YouTubeImportRequest with playlist URL
            
        Returns:
            JobCreatedResponse with the parent playlist job
        """
        try:
            # Extract playlist information
            playlist_info = self.playlist_extractor.extract_playlist(request.url)
            
            # Create parent playlist job
            # Parent jobs start in "processing" status because worker never claims them
            # They are managed entirely by core-api to aggregate child job statuses
            parent_job = JobRecord(
                user_id=request.user_id,
                source=JobSource.youtube,
                job_type=JobType.youtube_playlist,
                source_ref=request.url,
                status=JobStatus.processing,
                fingerprint=self.deduplication.fingerprint_for(
                    JobSource.youtube.value,
                    f"playlist:{playlist_info.playlist_id}"
                ),
                payload={
                    **request.metadata,
                    "playlist_id": playlist_info.playlist_id,
                    "playlist_title": playlist_info.playlist_title,
                },
                total_tracks=playlist_info.track_count,
                completed_tracks=0,
            )
            
            # Persist parent job
            self._persist_job(parent_job)
            self.deduplication.register(parent_job.fingerprint, parent_job.id)
            
            self.logger.info(
                f"Created parent playlist job with {playlist_info.track_count} tracks",
                extra={"job_id": parent_job.id, "playlist_id": playlist_info.playlist_id}
            )
            
            # Create child track jobs
            for track in playlist_info.tracks:
                child_job = JobRecord(
                    user_id=request.user_id,
                    source=JobSource.youtube,
                    job_type=JobType.youtube_track,
                    source_ref=track.url,
                    fingerprint=self.deduplication.fingerprint_for(
                        JobSource.youtube.value,
                        track.url
                    ),
                    payload={
                        **request.metadata,
                        "title": track.title,
                        "duration": track.duration,
                        "video_id": track.video_id,
                    },
                    parent_id=parent_job.id,
                )
                self._persist_job(child_job)
                self.deduplication.register(child_job.fingerprint, child_job.id)
                
                self.logger.debug(
                    f"Created child track job",
                    extra={"job_id": child_job.id, "parent_id": parent_job.id, "title": track.title}
                )
            
            # Publish parent job created event
            self.events.publish(
                EventRecord(
                    type="job.created",
                    payload={
                        "job_id": parent_job.id,
                        "user_id": request.user_id,
                        "source": JobSource.youtube.value,
                        "job_type": JobType.youtube_playlist.value,
                        "total_tracks": playlist_info.track_count,
                    },
                )
            )
            
            return JobCreatedResponse(job=parent_job, duplicate_of=None)
        
        except Exception as exc:
            self.logger.error(f"Failed to create playlist jobs: {str(exc)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to process playlist: {str(exc)}"
            )

    def create_plugin_job(self, plugin_name: str, request: PluginImportRequest) -> JobCreatedResponse:
        return self._create_job(
            user_id=request.user_id,
            source=JobSource.plugin,
            job_type=JobType.plugin,
            source_ref=request.source_ref,
            plugin_name=plugin_name,
            payload=request.metadata,
        )

    def _create_job(
        self,
        user_id: str,
        source: JobSource,
        job_type: JobType,
        source_ref: str,
        plugin_name: str | None,
        payload: dict,
    ) -> JobCreatedResponse:
        fingerprint = self.deduplication.fingerprint_for(plugin_name or source.value, source_ref)
        duplicate_of = self.deduplication.find_duplicate(fingerprint)
        job = JobRecord(
            user_id=user_id,
            source=source,
            job_type=job_type,
            plugin_name=plugin_name,
            source_ref=source_ref,
            fingerprint=fingerprint,
            payload=payload,
        )
        self._persist_job(job)
        self.deduplication.register(fingerprint, job.id)
        self.events.publish(
            EventRecord(
                type="job.created",
                payload={
                    "job_id": job.id,
                    "user_id": user_id,
                    "source": source.value,
                    "duplicate_of": duplicate_of,
                },
            )
        )
        return JobCreatedResponse(job=job, duplicate_of=duplicate_of)

    def mark_job_status(self, job_id: str, status_value: str) -> JobRecord:
        job = self.get_job(job_id)
        updated = job.model_copy(
            update={"status": status_value, "updated_at": datetime.now(timezone.utc)}
        )
        self._persist_job(updated)
        return updated

    def update_job(self, job_id: str, request: JobUpdateRequest) -> JobRecord:
        job = self.get_job(job_id)
        now = datetime.now(timezone.utc)
        updated = job.model_copy(
            update={
                "status": request.status,
                "last_error": request.last_error,
                "updated_at": now,
                "claimed_at": None if request.status != JobStatus.processing else job.claimed_at,
            }
        )
        self._persist_job(updated)
        
        self.logger.info(
            "Job updated",
            extra={"job_id": updated.id, "status": updated.status.value, "has_parent": job.parent_id is not None}
        )
        
        self.events.publish(
            EventRecord(
                type="job.updated",
                payload={
                    "job_id": updated.id,
                    "user_id": updated.user_id,
                    "status": updated.status.value,
                    "output_path": request.output_path,
                    "last_error": request.last_error,
                },
            )
        )
        
        # If this job has a parent (playlist), update parent status
        if job.parent_id:
            self.logger.info(
                "Child job completed, updating parent playlist",
                extra={"child_id": job_id, "parent_id": job.parent_id, "child_status": updated.status.value}
            )
            self._update_parent_playlist_status(job.parent_id, updated.status)
        
        return updated

    def get_child_jobs(self, parent_id: str) -> list[JobRecord]:
        """Get all child jobs for a parent (playlist) job.
        
        Args:
            parent_id: ID of the parent job
            
        Returns:
            List of child JobRecords
        """
        children: list[JobRecord] = []
        for path in sorted(self.jobs_dir.glob("*.json")):
            record = JobRecord.model_validate(self.store.read_json(path))
            if record.parent_id == parent_id:
                children.append(record)
        return children

    def _update_parent_playlist_status(self, parent_id: str, child_status: JobStatus) -> None:
        """Update parent playlist job status based on child job completion.
        
        Called when a child track job completes, failed, or is skipped.
        - If any child fails, mark parent as failed
        - If all children are done (completed/skipped/failed), aggregate the status
        
        Args:
            parent_id: ID of the parent playlist job
            child_status: Status of the child job that was just updated
        """
        parent = self.get_job(parent_id)
        if parent.job_type != JobType.youtube_playlist:
            self.logger.warning(f"update_parent_playlist_status called on non-playlist job {parent_id}")
            return
        
        children = self.get_child_jobs(parent_id)
        failed_children = [c for c in children if c.status == JobStatus.failed]
        completed_children = [c for c in children if c.status == JobStatus.completed]
        skipped_children = [c for c in children if c.status == JobStatus.skipped]
        pending_children = [c for c in children if c.status == JobStatus.pending]
        processing_children = [c for c in children if c.status == JobStatus.processing]
        
        total_done = len(completed_children) + len(failed_children) + len(skipped_children)
        total_children = len(children)
        
        self.logger.info(
            "Playlist progress update",
            extra={
                "parent_id": parent_id,
                "completed": len(completed_children),
                "failed": len(failed_children),
                "skipped": len(skipped_children),
                "processing": len(processing_children),
                "pending": len(pending_children),
                "total": total_children,
            }
        )
        
        new_status = parent.status
        
        # If any child failed, mark parent as failed
        if failed_children:
            new_status = JobStatus.failed
            self.logger.warning(
                "Marking playlist as failed due to child failures",
                extra={
                    "parent_id": parent_id,
                    "failed_children": [c.id for c in failed_children],
                }
            )
        # If all children are done, mark parent as completed
        elif total_done == total_children and pending_children == [] and processing_children == []:
            new_status = JobStatus.completed
            self.logger.info(
                "Marking playlist as completed - all children done",
                extra={"parent_id": parent_id, "total_tracks": total_children}
            )
        # Otherwise keep processing
        else:
            new_status = JobStatus.processing
        
        # Update parent job
        updated = parent.model_copy(
            update={
                "completed_tracks": len(completed_children),
                "status": new_status,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self._persist_job(updated)
        
        self.logger.info(
            "Playlist status updated",
            extra={
                "job_id": parent_id,
                "old_status": parent.status.value,
                "new_status": new_status.value,
                "completed_tracks": len(completed_children),
                "total_tracks": total_children,
            }
        )
        
        # Publish events
        self.events.publish(
            EventRecord(
                type="job.playlist_updated",
                payload={
                    "job_id": parent_id,
                    "user_id": parent.user_id,
                    "status": new_status.value,
                    "completed_tracks": len(completed_children),
                    "failed_tracks": len(failed_children),
                    "total_tracks": total_children,
                },
            )
        )
        
        # Publish completion event if playlist just completed
        if new_status == JobStatus.completed and parent.status != JobStatus.completed:
            self.events.publish(
                EventRecord(
                    type="job.playlist_completed",
                    payload={
                        "job_id": parent_id,
                        "user_id": parent.user_id,
                        "total_tracks": total_children,
                        "completed_tracks": len(completed_children),
                    },
                )
            )
        
        # Publish failure event if playlist just failed
        elif new_status == JobStatus.failed and parent.status != JobStatus.failed:
            self.events.publish(
                EventRecord(
                    type="job.playlist_failed",
                    payload={
                        "job_id": parent_id,
                        "user_id": parent.user_id,
                        "failed_tracks": len(failed_children),
                        "total_tracks": total_children,
                    },
                )
            )
    
    def update_playlist_progress(self, parent_id: str) -> JobRecord:
        """Update the completed_tracks count for a playlist job.
        
        Counts the number of completed child jobs and updates the parent job.
        
        Args:
            parent_id: ID of the parent playlist job
            
        Returns:
            Updated parent JobRecord
        """
        parent = self.get_job(parent_id)
        if parent.job_type != JobType.youtube_playlist:
            raise ValueError(f"Job {parent_id} is not a playlist job")
        
        children = self.get_child_jobs(parent_id)
        completed_count = sum(1 for child in children if child.status == JobStatus.completed)
        
        updated = parent.model_copy(
            update={
                "completed_tracks": completed_count,
                "updated_at": datetime.now(timezone.utc),
                "status": JobStatus.completed if completed_count == parent.total_tracks else parent.status,
            }
        )
        self._persist_job(updated)
        
        self.logger.info(
            f"Updated playlist progress: {completed_count}/{parent.total_tracks}",
            extra={"job_id": parent_id, "completed": completed_count, "total": parent.total_tracks}
        )
        
        # Publish event if playlist is now complete
        if updated.status == JobStatus.completed and parent.status != JobStatus.completed:
            self.events.publish(
                EventRecord(
                    type="job.playlist_completed",
                    payload={
                        "job_id": parent_id,
                        "user_id": parent.user_id,
                        "total_tracks": parent.total_tracks,
                        "completed_tracks": completed_count,
                    },
                )
            )
        
        return updated
