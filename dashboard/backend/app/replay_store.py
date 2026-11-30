"""SQLite-backed, atomic replay prevention for authenticated bot-agent messages.

This adapter supports processes sharing one SQLite database file on a filesystem
with SQLite locking semantics. Distributed deployments should provide a shared,
transactional nonce-store adapter (for example, PostgreSQL).
"""
from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path


_NONCE_RE = re.compile(r"^[0-9a-f]{32}$")
_MAX_INSTALLATION_ID_LENGTH = 128


class SQLiteNonceStore:
    """Persist consumed nonces and reject duplicate claims atomically."""

    def __init__(self, database: str | Path, *, timeout_seconds: float = 5.0) -> None:
        if str(database) == ":memory:":
            raise ValueError("Replay storage must use a persistent SQLite database file.")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("SQLite timeout must be a positive number.")
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.timeout_seconds = float(timeout_seconds)
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dashboard_agent_nonces (
                    installation_id TEXT NOT NULL,
                    nonce TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    PRIMARY KEY (installation_id, nonce)
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_dashboard_agent_nonces_expiry "
                "ON dashboard_agent_nonces (expires_at)"
            )
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, timeout=self.timeout_seconds, isolation_level=None)
        connection.execute(f"PRAGMA busy_timeout = {int(self.timeout_seconds * 1000)}")
        return connection

    @staticmethod
    def _validate(installation_id: str, nonce: str, expires_at: int, now: int) -> None:
        if (
            not isinstance(installation_id, str)
            or not installation_id
            or len(installation_id) > _MAX_INSTALLATION_ID_LENGTH
            or installation_id.strip() != installation_id
            or any(ord(character) < 32 for character in installation_id)
        ):
            raise ValueError("Installation ID must be a non-empty printable string of at most 128 characters.")
        if not isinstance(nonce, str) or not _NONCE_RE.fullmatch(nonce):
            raise ValueError("Nonce must be 32 lowercase hexadecimal characters.")
        if isinstance(expires_at, bool) or not isinstance(expires_at, int):
            raise ValueError("Nonce expiry must be an integer timestamp.")
        if isinstance(now, bool) or not isinstance(now, int):
            raise ValueError("Current time must be an integer timestamp.")
        if expires_at <= now:
            raise ValueError("Nonce expiry must be in the future.")

    def consume_nonce(
        self,
        installation_id: str,
        nonce: str,
        *,
        expires_at: int,
        now: int | None = None,
    ) -> bool:
        """Atomically consume a nonce; return False if it was already consumed."""
        current_time = int(time.time()) if now is None else now
        self._validate(installation_id, nonce, expires_at, current_time)
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM dashboard_agent_nonces WHERE expires_at <= ?",
                (current_time,),
            )
            cursor = connection.execute(
                "INSERT OR IGNORE INTO dashboard_agent_nonces "
                "(installation_id, nonce, expires_at) VALUES (?, ?, ?)",
                (installation_id, nonce, expires_at),
            )
            accepted = cursor.rowcount == 1
            connection.commit()
            return accepted
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
