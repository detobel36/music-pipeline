from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.dependencies import get_event_service, get_job_service, require_worker_token
from app.models.events import EventRecord
from app.models.jobs import JobRecord, JobUpdateRequest, WorkerJobPayload
from app.services.events import EventService
from app.services.jobs import JobService

router = APIRouter(prefix="/worker", tags=["worker"], dependencies=[Depends(require_worker_token)])


@router.get("/jobs/next", response_model=WorkerJobPayload)
def claim_next_job(
    response: Response,
    service: JobService = Depends(get_job_service),
) -> WorkerJobPayload | None:
    job = service.claim_next_job()
    if job is None:
        response.status_code = status.HTTP_204_NO_CONTENT
        return response
    return job


@router.post("/jobs/{id}/update", response_model=JobRecord)
def update_job(
    id: str,
    request: JobUpdateRequest,
    service: JobService = Depends(get_job_service),
) -> JobRecord:
    return service.update_job(id, request)


@router.post("/events", response_model=EventRecord)
def publish_event(
    event: EventRecord,
    service: EventService = Depends(get_event_service),
) -> EventRecord:
    service.publish(event)
    return event
