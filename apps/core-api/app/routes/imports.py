from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user, get_job_service, get_plugin_service, get_listenbrainz_import_service
from app.models.imports import PluginImportRequest, YouTubeImportRequest, ListenBrainzImportRequest
from app.models.jobs import JobCreatedResponse
from app.services.auth import AuthenticatedUser
from app.services.jobs import JobService
from app.services.plugins import PluginService

router = APIRouter(prefix="/import", tags=["import"])


@router.post("/youtube", response_model=JobCreatedResponse, status_code=201)
def import_youtube(
    payload: YouTubeImportRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: JobService = Depends(get_job_service),
) -> JobCreatedResponse:
    if payload.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token does not match user")
    return service.create_youtube_job(payload)


@router.post("/plugin/{pluginName}", response_model=JobCreatedResponse, status_code=201)
def import_plugin(
    pluginName: str,
    payload: PluginImportRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    jobs: JobService = Depends(get_job_service),
    plugins: PluginService = Depends(get_plugin_service),
) -> JobCreatedResponse:
    if payload.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token does not match user")
    plugins.get_plugin(pluginName)
    return jobs.create_plugin_job(pluginName, payload)


@router.post("/listenbrainz", status_code=201)
async def import_listenbrainz(
    payload: ListenBrainzImportRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: ListenBrainzImportService = Depends(get_listenbrainz_import_service),
):
    if payload.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token does not match user")
    return await service.import_recommendations(payload)
