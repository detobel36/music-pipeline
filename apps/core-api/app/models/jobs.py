from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class JobStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    skipped = "skipped"
    failed = "failed"


class JobSource(str, Enum):
    youtube = "youtube"
    plugin = "plugin"


class JobType(str, Enum):
    youtube_playlist = "youtube_playlist"
    youtube_track = "youtube_track"
    plugin = "plugin"


class JobRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    source: JobSource
    job_type: JobType | None = None
    plugin_name: str | None = None
    source_ref: str
    fingerprint: str
    status: JobStatus = JobStatus.pending
    attempts: int = 0
    claimed_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = Field(default_factory=dict)
    parent_id: str | None = None
    total_tracks: int | None = None
    completed_tracks: int = 0

    @field_validator("job_type", mode="before")
    @classmethod
    def infer_job_type(cls, v: Any, info: Any) -> JobType:
        """Infer job_type from other fields if not provided.
        
        This handles backward compatibility with existing jobs that don't have job_type set.
        """
        # If job_type is explicitly provided, use it
        if v is not None:
            return v
        
        # Get the data to check other fields
        data = info.data
        source = data.get("source")
        parent_id = data.get("parent_id")
        total_tracks = data.get("total_tracks")
        
        # Infer based on other fields
        if parent_id is not None:
            # Child job in a playlist
            return JobType.youtube_track
        elif source == "youtube" and total_tracks is not None:
            # Parent playlist job
            return JobType.youtube_playlist
        elif source == "youtube":
            # Single YouTube track (legacy or explicitly single)
            return JobType.youtube_track
        elif source == "plugin":
            return JobType.plugin
        
        # Fallback (shouldn't happen)
        return JobType.youtube_track


class JobCreatedResponse(BaseModel):
    job: JobRecord
    duplicate_of: str | None = None


class WorkerTrackPayload(BaseModel):
    title: str
    artist: str | None = None
    album: str | None = None
    sourceUrl: str
    fingerprint: str


class WorkerJobPayload(BaseModel):
    jobId: str
    userId: str
    track: WorkerTrackPayload


class JobUpdateRequest(BaseModel):
    status: JobStatus
    last_error: str | None = None
    output_path: str | None = None
