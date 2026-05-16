from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class YouTubeSearchRequest(BaseModel):
    query: str
    limit: int = Field(default=10, ge=1, le=50)


class SearchItem(BaseModel):
    id: str
    title: str
    url: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    results: list[SearchItem] = Field(default_factory=list)
