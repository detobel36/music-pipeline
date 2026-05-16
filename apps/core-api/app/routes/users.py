from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_current_user_for_path, get_user_service
from app.models.users import UserCreateRequest, UserRecord, UserSettingsUpdate
from app.services.auth import AuthenticatedUser
from app.services.users import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserRecord, status_code=201)
def create_user(payload: UserCreateRequest, service: UserService = Depends(get_user_service)) -> UserRecord:
    return service.create_user(payload)


@router.get("/{id}", response_model=UserRecord)
def get_user(
    id: str,
    _: AuthenticatedUser = Depends(get_current_user_for_path),
    service: UserService = Depends(get_user_service),
) -> UserRecord:
    return service.get_user(id)


@router.post("/{id}/settings", response_model=UserRecord)
def update_user_settings(
    id: str,
    payload: UserSettingsUpdate,
    _: AuthenticatedUser = Depends(get_current_user_for_path),
    service: UserService = Depends(get_user_service),
) -> UserRecord:
    return service.upsert_settings(id, payload)
