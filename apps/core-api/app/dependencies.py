from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, Header, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.services.dedup import DeduplicationService
from app.services.auth import AuthService, AuthenticatedUser
from app.services.events import EventService
from app.services.filesystem import FileStore
from app.services.jobs import JobService
from app.services.plugins import PluginService
from app.services.search import SearchService
from app.services.users import UserService
from app.services.listenbrainz import ListenBrainzService
from app.services.listenbrainz_import import ListenBrainzImportService

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_file_store() -> FileStore:
    return FileStore()


@lru_cache(maxsize=1)
def get_event_service() -> EventService:
    return EventService()


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    return AuthService()


@lru_cache(maxsize=1)
def get_deduplication_service() -> DeduplicationService:
    settings = get_settings()
    return DeduplicationService(settings.dedup_index_file, get_file_store())


@lru_cache(maxsize=1)
def get_user_service() -> UserService:
    settings = get_settings()
    return UserService(settings.users_dir, get_file_store(), get_auth_service())


@lru_cache(maxsize=1)
def get_plugin_service() -> PluginService:
    settings = get_settings()
    return PluginService(settings.plugins_file, get_file_store())


@lru_cache(maxsize=1)
def get_job_service() -> JobService:
    settings = get_settings()
    return JobService(
        settings.jobs_dir,
        get_file_store(),
        get_deduplication_service(),
        get_event_service(),
        settings.worker_claim_timeout_seconds,
    )


@lru_cache(maxsize=1)
def get_search_service() -> SearchService:
    return SearchService()


@lru_cache(maxsize=1)
def get_listenbrainz_service() -> ListenBrainzService:
    return ListenBrainzService()


@lru_cache(maxsize=1)
def get_listenbrainz_import_service() -> ListenBrainzImportService:
    return ListenBrainzImportService(
        get_listenbrainz_service(),
        get_search_service(),
        get_job_service(),
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    return auth_service.authenticate_token(credentials.credentials)


def get_current_user_for_path(
    id: str = Path(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    if current_user.user_id != id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token does not match user")
    return current_user


def require_worker_token(x_worker_token: str | None = Header(default=None)) -> None:
    settings = get_settings()
    if x_worker_token != settings.worker_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid worker token")
