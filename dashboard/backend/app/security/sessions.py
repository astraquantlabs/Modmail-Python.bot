"""Server-side, expiring dashboard sessions."""
from __future__ import annotations

from dataclasses import dataclass
import secrets
import time


@dataclass(frozen=True)
class SessionRecord:
    user_id: str
    csrf_token: str
    expires_at: float


class SessionStore:
    """Process-local session store; distributed deployments need a shared adapter."""

    def __init__(self, ttl_seconds: int = 3600, clock=time.monotonic):
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be positive")
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._sessions: dict[str, SessionRecord] = {}

    def create(self, user_id: str) -> tuple[str, SessionRecord]:
        if not isinstance(user_id, str) or not user_id.isdecimal():
            raise ValueError("user_id must be a Discord snowflake string")
        now = self._clock()
        self._purge_expired(now)
        session_id = secrets.token_urlsafe(32)
        record = SessionRecord(
            user_id=user_id,
            csrf_token=secrets.token_urlsafe(32),
            expires_at=now + self._ttl_seconds,
        )
        self._sessions[session_id] = record
        return session_id, record

    def get(self, session_id: str | None) -> SessionRecord | None:
        if not isinstance(session_id, str) or not session_id:
            return None
        record = self._sessions.get(session_id)
        if record is None:
            return None
        if record.expires_at <= self._clock():
            self._sessions.pop(session_id, None)
            return None
        return record

    def revoke(self, session_id: str | None) -> bool:
        if not isinstance(session_id, str) or not session_id:
            return False
        return self._sessions.pop(session_id, None) is not None

    def _purge_expired(self, now: float) -> None:
        self._sessions = {
            session_id: record
            for session_id, record in self._sessions.items()
            if record.expires_at > now
        }
