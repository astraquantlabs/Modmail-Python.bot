"""Signed, server-side, expiring dashboard sessions."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import secrets
import time


@dataclass(frozen=True)
class SessionRecord:
    user_id: str
    csrf_token: str
    expires_at: float
    access_token: str = ""
    username: str | None = None
    avatar: str | None = None


class SessionStore:
    """Process-local sessions with HMAC-signed identifiers and CSRF tokens.

    The process-local backend is intentionally single-instance. Distributed
    deployments must replace it with a shared transactional session adapter.
    """

    def __init__(
        self,
        ttl_seconds: int = 3600,
        clock=time.monotonic,
        *,
        session_secret: str | bytes | None = None,
        csrf_secret: str | bytes | None = None,
    ):
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be positive")
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._session_secret = self._key_bytes(session_secret)
        self._csrf_secret = self._key_bytes(csrf_secret)
        self._sessions: dict[str, SessionRecord] = {}

    @staticmethod
    def _key_bytes(value: str | bytes | None) -> bytes:
        if value is None:
            return secrets.token_bytes(32)
        return value.encode("utf-8") if isinstance(value, str) else value

    @staticmethod
    def _signature(secret: bytes, value: str) -> str:
        return hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()

    def _valid_session_id(self, session_id: str) -> bool:
        try:
            nonce, supplied_signature = session_id.split(".", 1)
        except ValueError:
            return False
        if not nonce or not supplied_signature:
            return False
        expected = self._signature(self._session_secret, nonce)
        return hmac.compare_digest(expected, supplied_signature)

    def create(
        self,
        user_id: str,
        *,
        access_token: str = "",
        username: str | None = None,
        avatar: str | None = None,
    ) -> tuple[str, SessionRecord]:
        if not isinstance(user_id, str) or not user_id.isdecimal():
            raise ValueError("user_id must be a Discord snowflake string")
        if not isinstance(access_token, str):
            raise ValueError("access_token must be a string")
        now = self._clock()
        self._purge_expired(now)
        nonce = secrets.token_urlsafe(32)
        session_id = f"{nonce}.{self._signature(self._session_secret, nonce)}"
        csrf_nonce = secrets.token_urlsafe(32)
        csrf_token = self._signature(
            self._csrf_secret, f"{session_id}:{csrf_nonce}"
        )
        record = SessionRecord(
            user_id=user_id,
            csrf_token=csrf_token,
            expires_at=now + self._ttl_seconds,
            access_token=access_token,
            username=username if isinstance(username, str) else None,
            avatar=avatar if isinstance(avatar, str) else None,
        )
        self._sessions[session_id] = record
        return session_id, record

    def get(self, session_id: str | None) -> SessionRecord | None:
        if not isinstance(session_id, str) or not session_id:
            return None
        if not self._valid_session_id(session_id):
            return None
        record = self._sessions.get(session_id)
        if record is None:
            return None
        if record.expires_at <= self._clock():
            self._sessions.pop(session_id, None)
            return None
        return record

    def revoke(self, session_id: str | None) -> bool:
        if not isinstance(session_id, str) or not self._valid_session_id(session_id):
            return False
        return self._sessions.pop(session_id, None) is not None

    def _purge_expired(self, now: float) -> None:
        self._sessions = {
            session_id: record
            for session_id, record in self._sessions.items()
            if record.expires_at > now
        }
