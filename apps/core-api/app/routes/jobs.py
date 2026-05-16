from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user, get_current_user_for_path, get_job_service
from app.models.jobs import JobRecord
from app.services.auth import AuthenticatedUser
from app.services.jobs import JobService

router = APIRouter(tags=["jobs"])


@router.get("/jobs/{id}", response_model=JobRecord)
def get_job(
    id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: JobService = Depends(get_job_service),
) -> JobRecord:
    job = service.get_job(id)
    if job.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token does not match job owner")
    return job


@router.get("/users/{id}/jobs", response_model=list[JobRecord])
def list_user_jobs(
    id: str,
    _: AuthenticatedUser = Depends(get_current_user_for_path),
    service: JobService = Depends(get_job_service),
) -> list[JobRecord]:
    return service.list_jobs_for_user(id)
