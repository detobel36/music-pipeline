from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class YouTubeImportRequest(BaseModel):
    user_id: str
    url: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class PluginImportRequest(BaseModel):
    user_id: str
    source_ref: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ListenBrainzImportRequest(BaseModel):
    user_id: str
    listenbrainz_username: str
    count: int = Field(default=10, ge=1, le=50)
