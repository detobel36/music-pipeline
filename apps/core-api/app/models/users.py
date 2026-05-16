from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class UserCreateRequest(BaseModel):
    id: str = Field(min_length=3, max_length=128)
    password: str = Field(min_length=8, max_length=256)
    settings: dict[str, Any] = Field(default_factory=dict)


class UserLoginRequest(BaseModel):
    id: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str


class UserSettingsUpdate(BaseModel):
    settings: dict[str, Any] = Field(default_factory=dict)


class UserRecord(BaseModel):
    id: str
    settings: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StoredUserRecord(UserRecord):
    password_hash: str
    password_salt: str
