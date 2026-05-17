from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


@dataclass(frozen=True)
class TrackPayload:
    title: str
    artist: str | None
    album: str | None
    source_url: str
    fingerprint: str


@dataclass(frozen=True)
class WorkerJob:
    job_id: str
    user_id: str
    track: TrackPayload


class CoreApiClient:
    def __init__(self, base_url: str, worker_token: str, timeout_seconds: float = 10) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.logger = logging.getLogger("worker.core_client")
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST"),
        )
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "Content-Type": "application/json",
                "X-Worker-Token": worker_token,
            }
        )
        self.session.mount("http://", HTTPAdapter(max_retries=retry))
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def poll_next_job(self) -> WorkerJob | None:
        try:
            self.logger.debug(f"polling for next job from {self.base_url}/worker/jobs/next")
            response = self.session.get(
                f"{self.base_url}/worker/jobs/next", timeout=self.timeout_seconds
            )
            self.logger.debug(
                "poll response received",
                extra={"status_code": response.status_code, "headers": dict(response.headers)},
            )
            
            if response.status_code == 204:
                self.logger.debug("no job available (204 No Content)")
                return None
            
            response.raise_for_status()
            payload = response.json()
            
            self.logger.debug(
                "job payload received",
                extra={
                    "job_id": payload.get("jobId"),
                    "user_id": payload.get("userId"),
                    "payload_keys": list(payload.keys()),
                },
            )
            
            job = WorkerJob(
                job_id=payload["jobId"],
                user_id=payload["userId"],
                track=TrackPayload(
                    title=payload["track"]["title"],
                    artist=payload["track"].get("artist"),
                    album=payload["track"].get("album"),
                    source_url=payload["track"]["sourceUrl"],
                    fingerprint=payload["track"]["fingerprint"],
                ),
            )
            self.logger.info(
                "job parsed successfully",
                extra={"job_id": job.job_id, "user_id": job.user_id},
            )
            return job
        except Exception as exc:
            self.logger.error(
                "error polling for next job",
                extra={"error": str(exc), "error_type": type(exc).__name__},
                exc_info=True,
            )
            raise

    def update_job(
        self,
        job_id: str,
        status: str,
        *,
        last_error: str | None = None,
        output_path: str | None = None,
    ) -> dict[str, Any]:
        self.logger.info(
            "updating job status",
            extra={"job_id": job_id, "status": status, "has_error": last_error is not None},
        )
        try:
            response = self.session.post(
                f"{self.base_url}/worker/jobs/{job_id}/update",
                json={"status": status, "last_error": last_error, "output_path": output_path},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            result = response.json()
            self.logger.debug(
                "job status updated successfully",
                extra={"job_id": job_id, "status": status},
            )
            return result
        except Exception as exc:
            self.logger.error(
                "failed to update job status",
                extra={"job_id": job_id, "status": status, "error": str(exc)},
                exc_info=True,
            )
            raise

    def publish_event(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.logger.info(
            "publishing event",
            extra={"event_type": event_type, "payload_keys": list(payload.keys())},
        )
        try:
            response = self.session.post(
                f"{self.base_url}/worker/events",
                json={"type": event_type, "payload": payload},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            result = response.json()
            self.logger.debug("event published successfully", extra={"event_type": event_type})
            return result
        except Exception as exc:
            self.logger.error(
                "failed to publish event",
                extra={"event_type": event_type, "error": str(exc)},
                exc_info=True,
            )
            raise
