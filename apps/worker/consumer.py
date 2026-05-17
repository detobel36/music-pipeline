from __future__ import annotations

import logging
from pathlib import Path
import re
import tempfile
import time

from core_client import CoreApiClient, WorkerJob
from downloader import AudioDownloader
from fingerprint import FingerprintStore
from metadata.resolver import MetadataResolver
from tagging.writer import TagWriter
from tagging.cover import CoverManager
from organizer import FileOrganizer


class JobConsumer:
    def __init__(
        self,
        *,
        client: CoreApiClient,
        downloader: AudioDownloader,
        fingerprints: FingerprintStore,
        metadata_resolver: MetadataResolver,
        tag_writer: TagWriter,
        cover_manager: CoverManager,
        organizer: FileOrganizer,
        music_dir: str,
        poll_interval_seconds: float,
        max_job_attempts: int,
        retry_backoff_seconds: float,
    ) -> None:
        self.client = client
        self.downloader = downloader
        self.fingerprints = fingerprints
        self.metadata_resolver = metadata_resolver
        self.tag_writer = tag_writer
        self.cover_manager = cover_manager
        self.organizer = organizer
        self.music_dir = Path(music_dir)
        self.poll_interval_seconds = poll_interval_seconds
        self.max_job_attempts = max_job_attempts
        self.retry_backoff_seconds = retry_backoff_seconds
        self.logger = logging.getLogger("worker.consumer")
        self.music_dir.mkdir(parents=True, exist_ok=True)

    def run_forever(self) -> None:
        self.logger.info("worker starting", extra={"poll_interval": self.poll_interval_seconds})
        poll_count = 0
        while True:
            try:
                poll_count += 1
                self.logger.debug("polling for next job", extra={"poll_count": poll_count})
                job = self.client.poll_next_job()
                if job is None:
                    self.logger.debug("no job available")
                    time.sleep(self.poll_interval_seconds)
                    continue
                self.logger.info(
                    "job received from poll",
                    extra={"job_id": job.job_id, "user_id": job.user_id},
                )
                self.process_job(job)
            except Exception:
                self.logger.exception("worker loop error")
                time.sleep(self.poll_interval_seconds)

    def process_job(self, job: WorkerJob) -> None:
        self.logger.info(
            "starting job processing",
            extra={
                "job_id": job.job_id,
                "user_id": job.user_id,
                "title": job.track.title,
                "source_url": job.track.source_url,
                "fingerprint": job.track.fingerprint[:16],
            },
        )
        
        if self.fingerprints.contains(job.track.fingerprint):
            self.logger.info(
                "job skipped due to duplicate fingerprint",
                extra={"job_id": job.job_id, "user_id": job.user_id},
            )
            self._mark_skipped(job, "duplicate fingerprint")
            return

        last_error: str | None = None
        for attempt in range(1, self.max_job_attempts + 1):
            try:
                self.logger.info(
                    "job attempt starting",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "attempt": attempt,
                        "max_attempts": self.max_job_attempts,
                    },
                )
                self._download_and_store(job, attempt)
                self.logger.info(
                    "job attempt succeeded",
                    extra={"job_id": job.job_id, "user_id": job.user_id, "attempt": attempt},
                )
                return
            except Exception as exc:
                last_error = str(exc)
                self.logger.warning(
                    "job attempt failed",
                    extra={"job_id": job.job_id, "user_id": job.user_id, "attempt": attempt, "reason": last_error},
                )
                if attempt < self.max_job_attempts:
                    backoff_time = self.retry_backoff_seconds * attempt
                    self.logger.info(
                        "waiting before retry",
                        extra={"job_id": job.job_id, "wait_seconds": backoff_time},
                    )
                    time.sleep(backoff_time)

        self.logger.error(
            "job permanently failed, updating status",
            extra={"job_id": job.job_id, "user_id": job.user_id, "reason": last_error},
        )
        try:
            self.client.update_job(job.job_id, "failed", last_error=last_error)
            self.client.publish_event(
                "track.failed",
                {"jobId": job.job_id, "userId": job.user_id, "reason": last_error},
            )
        except Exception as exc:
            self.logger.error(
                "failed to update job status after failure",
                extra={"job_id": job.job_id, "reason": str(exc)},
            )
        self.logger.error(
            "job failed",
            extra={"job_id": job.job_id, "user_id": job.user_id, "reason": last_error},
        )

    def _download_and_store(self, job: WorkerJob, attempt: int) -> None:
        with tempfile.TemporaryDirectory(prefix=f"worker-{job.job_id}-") as tmpdir:
            workspace = Path(tmpdir)
            stem = self._slugify(job.track.title) or job.job_id

            # Step 1: Download audio
            try:
                download_result = self.downloader.download(
                    job.track.source_url, workspace, stem
                )
                self.logger.info(
                    "download completed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "path": str(download_result.file_path),
                    },
                )
            except Exception as exc:
                self.logger.error(
                    "download failed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                        "attempt": attempt,
                    },
                )
                raise

            # Step 2: Resolve metadata from multiple sources
            try:
                metadata = self.metadata_resolver.resolve(
                    download_result.youtube_info,
                    title=job.track.title,
                    artist=job.track.artist,
                    album=job.track.album,
                )
                self.logger.info(
                    "metadata resolved",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "title": metadata.title,
                        "artist": metadata.artist_string,
                        "confidence": metadata.confidence,
                    },
                )
            except Exception as exc:
                self.logger.error(
                    "metadata resolution failed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                        "attempt": attempt,
                    },
                )
                raise

            # Step 3: Write ID3 tags
            try:
                self.tag_writer.write_tags(download_result.file_path, metadata)
                self.logger.info(
                    "tags written",
                    extra={"job_id": job.job_id, "user_id": job.user_id},
                )
            except Exception as exc:
                self.logger.error(
                    "tag writing failed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                    },
                )
                raise

            # Step 4: Download and embed album cover
            try:
                cover_data = self.cover_manager.get_cover(metadata)
                if cover_data:
                    cover_mime = self.cover_manager.determine_mime_type(cover_data)
                    self.tag_writer.write_cover(
                        download_result.file_path, cover_data, cover_mime
                    )
                    self.logger.info(
                        "cover embedded",
                        extra={"job_id": job.job_id, "user_id": job.user_id},
                    )
                else:
                    self.logger.info(
                        "no cover available",
                        extra={"job_id": job.job_id, "user_id": job.user_id},
                    )
            except Exception as exc:
                self.logger.warning(
                    "cover embedding failed (non-fatal)",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                    },
                )

            # Step 5: Organize file deterministically
            try:
                final_path = self.organizer.organize(download_result.file_path, metadata)
                self.logger.info(
                    "file organized",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "path": str(final_path),
                    },
                )
            except Exception as exc:
                self.logger.error(
                    "file organization failed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                    },
                )
                raise

            # Step 6: Register fingerprint for deduplication
            try:
                self.fingerprints.register(job.track.fingerprint, final_path)
                self.logger.info(
                    "fingerprint registered",
                    extra={"job_id": job.job_id, "user_id": job.user_id},
                )
            except Exception as exc:
                self.logger.warning(
                    "fingerprint registration failed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                    },
                )

            # Step 7: Update job status
            try:
                self.client.update_job(job.job_id, "completed", output_path=str(final_path))
                self.client.publish_event(
                    "track.downloaded",
                    {
                        "jobId": job.job_id,
                        "userId": job.user_id,
                        "path": str(final_path),
                        "attempt": attempt,
                        "metadata": {
                            "title": metadata.title,
                            "artist": metadata.artist_string,
                            "album": metadata.album,
                            "confidence": metadata.confidence,
                        },
                    },
                )
                self.logger.info(
                    "job completed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "path": str(final_path),
                    },
                )
            except Exception as exc:
                self.logger.error(
                    "job status update failed",
                    extra={
                        "job_id": job.job_id,
                        "user_id": job.user_id,
                        "reason": str(exc),
                    },
                )
                raise

    def _mark_skipped(self, job: WorkerJob, reason: str) -> None:
        self.logger.info(
            "marking job as skipped",
            extra={"job_id": job.job_id, "user_id": job.user_id, "reason": reason},
        )
        try:
            self.client.update_job(job.job_id, "skipped", last_error=reason)
            self.client.publish_event(
                "track.skipped",
                {"jobId": job.job_id, "userId": job.user_id, "reason": reason},
            )
            self.logger.info(
                "job skipped",
                extra={"job_id": job.job_id, "user_id": job.user_id, "reason": reason},
            )
        except Exception as exc:
            self.logger.error(
                "failed to mark job as skipped",
                extra={"job_id": job.job_id, "reason": str(exc)},
            )

    def _slugify(self, value: str) -> str:
        normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-")
        return normalized[:120]
