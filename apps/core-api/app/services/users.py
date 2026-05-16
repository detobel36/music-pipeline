from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.models.users import StoredUserRecord, UserCreateRequest, UserLoginRequest, UserRecord, UserSettingsUpdate
from app.services.auth import AuthService
from app.services.filesystem import FileStore


class UserService:
    def __init__(self, users_dir, store: FileStore, auth: AuthService) -> None:
        self.users_dir = users_dir
        self.store = store
        self.auth = auth

    def _user_path(self, user_id: str):
        return self.users_dir / f"{user_id}.json"

    def _get_stored_user(self, user_id: str) -> StoredUserRecord:
        path = self._user_path(user_id)
        if not path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return StoredUserRecord.model_validate(self.store.read_json(path))

    def get_user(self, user_id: str) -> UserRecord:
        return self._to_public_user(self._get_stored_user(user_id))

    def _to_public_user(self, user: StoredUserRecord) -> UserRecord:
        return UserRecord(
            id=user.id,
            settings=user.settings,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    def create_user(self, payload: UserCreateRequest) -> UserRecord:
        path = self._user_path(payload.id)
        if path.exists():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")

        now = datetime.now(timezone.utc)
        password_hash, password_salt = self.auth.hash_password(payload.password)
        record = StoredUserRecord(
            id=payload.id,
            settings=payload.settings,
            created_at=now,
            updated_at=now,
            password_hash=password_hash,
            password_salt=password_salt,
        )
        self.store.write_json(path, record.model_dump(mode="json"))
        return self._to_public_user(record)

    def login(self, payload: UserLoginRequest) -> str:
        user = self._get_stored_user(payload.id)
        if not self.auth.verify_password(payload.password, user.password_hash, user.password_salt):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        return self.auth.issue_token(user.id)

    def upsert_settings(self, user_id: str, update: UserSettingsUpdate) -> UserRecord:
        now = datetime.now(timezone.utc)
        current = self._get_stored_user(user_id)
        record = current.model_copy(
            update={
                "settings": {**current.settings, **update.settings},
                "updated_at": now,
            }
        )

        self.store.write_json(self._user_path(user_id), record.model_dump(mode="json"))
        return self._to_public_user(record)
