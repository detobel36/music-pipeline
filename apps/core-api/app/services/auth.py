from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from fastapi import HTTPException, status


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    token: str


class AuthService:
    def __init__(self) -> None:
        self._tokens: dict[str, str] = {}

    def hash_password(self, password: str, salt: bytes | None = None) -> tuple[str, str]:
        password_salt = salt or secrets.token_bytes(16)
        hashed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), password_salt, 200_000)
        return hashed.hex(), password_salt.hex()

    def verify_password(self, password: str, password_hash: str, password_salt: str) -> bool:
        computed_hash, _ = self.hash_password(password, bytes.fromhex(password_salt))
        return hmac.compare_digest(computed_hash, password_hash)

    def issue_token(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        self._tokens[token] = user_id
        return token

    def authenticate_token(self, token: str) -> AuthenticatedUser:
        user_id = self._tokens.get(token)
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        return AuthenticatedUser(user_id=user_id, token=token)
