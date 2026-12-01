"""OAuth2 login state protection with in-memory and persistent stores."""
from __future__ import annotations

import hashlib
from pathlib import Path
import secrets
import sqlite3
import time


class OAuthStateError(ValueError):
    """Raised when an OAuth state value is missing or malformed."""


class OAuthStateStore:
    """In-memory, one-time OAuth state store for tests and single-process use."""

    def __init__(self, ttl_seconds: int = 600, clock=time.monotonic):
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or ttl_seconds < 1:
            raise ValueError("ttl_seconds must be a positive integer")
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


class SQLiteOAuthStateStore:
    """Persistent, atomic, single-use OAuth state storage.

    Only SHA-256 digests are stored. A transaction ensures concurrent API
    workers sharing this SQLite database cannot consume the same state twice.
    Use a shared transactional adapter before deploying across multiple hosts.
    """

    def __init__(
        self,
        database: str | Path,
        ttl_seconds: int = 600,
        clock=time.time,
        *,
        timeout_seconds: float = 5.0,
    ):
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or ttl_seconds < 1:
            raise ValueError("ttl_seconds must be a positive integer")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if str(database) == ":memory:":
            raise ValueError("OAuth state storage must use a persistent database file.")
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._timeout_seconds = float(timeout_seconds)
        connection = self._connect()
        try:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS dashboard_oauth_states (
                    state_digest TEXT PRIMARY KEY,
                    expires_at REAL NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_dashboard_oauth_states_expiry "
                "ON dashboard_oauth_states (expires_at)"
            )
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database, timeout=self._timeout_seconds, isolation_level=None
        )
        connection.execute(
            f"PRAGMA busy_timeout = {int(self._timeout_seconds * 1000)}"
        )
        return connection

    @staticmethod
    def _digest(state: str) -> str:
        return hashlib.sha256(state.encode("utf-8")).hexdigest()

    def issue(self) -> str:
        state = secrets.token_urlsafe(32)
        expires_at = self._clock() + self._ttl_seconds
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM dashboard_oauth_states WHERE expires_at <= ?",
                (self._clock(),),
            )
            connection.execute(
                "INSERT INTO dashboard_oauth_states (state_digest, expires_at) VALUES (?, ?)",
                (self._digest(state), expires_at),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return state

    def consume(self, state: str) -> bool:
        if not isinstance(state, str) or not state:
            raise OAuthStateError("OAuth state is required.")
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "DELETE FROM dashboard_oauth_states "
                "WHERE state_digest = ? AND expires_at > ?",
                (self._digest(state), self._clock()),
            )
            connection.commit()
            return cursor.rowcount == 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
