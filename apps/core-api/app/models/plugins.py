from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field, HttpUrl


class PluginRecord(BaseModel):
    name: str
    version: str
    description: str | None = None
    endpoint: HttpUrl | None = None
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PluginRegistry(BaseModel):
    plugins: list[PluginRecord] = Field(default_factory=list)


class PluginRegisterRequest(BaseModel):
    plugin: PluginRecord
