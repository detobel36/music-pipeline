from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_user_service
from app.models.users import TokenResponse, UserLoginRequest
from app.services.users import UserService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, service: UserService = Depends(get_user_service)) -> TokenResponse:
    token = service.login(payload)
    return TokenResponse(access_token=token, user_id=payload.id)
