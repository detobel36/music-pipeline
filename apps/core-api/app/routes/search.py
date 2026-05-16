from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_search_service
from app.models.search import SearchResponse, YouTubeSearchRequest
from app.services.search import SearchService

router = APIRouter(prefix="/search", tags=["search"])


@router.post("/youtube", response_model=SearchResponse)
def search_youtube(
    payload: YouTubeSearchRequest,
    service: SearchService = Depends(get_search_service),
) -> SearchResponse:
    return service.search_youtube(payload)
