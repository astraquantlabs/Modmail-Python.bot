"""OAuth2 login state protection."""
from __future__ import annotations

import secrets
import time


class OAuthStateError(ValueError):
    """Raised when an OAuth state value is missing or malformed."""


class OAuthStateStore:
    """In-memory, one-time OAuth state store for a single dashboard process."""

    def __init__(self, ttl_seconds: int = 600, clock=time.monotonic):
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be positive")
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._states: dict[str, float] = {}

    def issue(self) -> str:
        now = self._clock()
        self._states = {
            state: expires_at
            for state, expires_at in self._states.items()
            if expires_at > now
        }
        state = secrets.token_urlsafe(32)
        self._states[state] = now + self._ttl_seconds
        return state

    def consume(self, state: str) -> bool:
        if not isinstance(state, str) or not state:
            raise OAuthStateError("OAuth state is required.")
        expires_at = self._states.pop(state, None)
        return expires_at is not None and expires_at > self._clock()
