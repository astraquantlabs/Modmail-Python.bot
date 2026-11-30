"""Signed, server-side, expiring dashboard sessions."""
from __future__ import annotations

from contextlib import contextmanager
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


class SQLiteSessionStore(SessionStore):
    """Persistent SQLite sessions with authenticated encryption for OAuth tokens.

    Session identifiers and CSRF tokens remain signed. OAuth access tokens are
    encrypted with AES-GCM using a key derived from the server-side session secret.
    Use a stable secret and a persistent database path across API restarts.
    """

    def __init__(
        self,
        database_path,
        ttl_seconds: int = 3600,
        clock=time.time,
        *,
        session_secret: str | bytes | None = None,
        csrf_secret: str | bytes | None = None,
    ):
        from pathlib import Path
        import sqlite3

        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        super().__init__(
            ttl_seconds,
            clock,
            session_secret=session_secret,
            csrf_secret=csrf_secret,
        )
        self._sqlite3 = sqlite3
        self._database_path = Path(database_path)
        if str(self._database_path) == ":memory:":
            raise ValueError("Persistent sessions require a file-backed SQLite database.")
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        encryption_key = hashlib.sha256(
            b"programming-bot-dashboard-session-encryption\x00"
            + self._session_secret
        ).digest()
        self._cipher = AESGCM(encryption_key)
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dashboard_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    csrf_token TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    access_token_ciphertext BLOB NOT NULL,
                    username TEXT,
                    avatar TEXT
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_dashboard_sessions_expiry "
                "ON dashboard_sessions(expires_at)"
            )

    def _connect(self):
        connection = self._sqlite3.connect(
            str(self._database_path), timeout=10.0
        )
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _purge_expired(self, now: float) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM dashboard_sessions WHERE expires_at <= ?",
                (now,),
            )

    def create(
        self,
        user_id: str,
        *,
        access_token: str = "",
        username: str | None = None,
        avatar: str | None = None,
    ) -> tuple[str, SessionRecord]:
        if not isinstance(access_token, str):
            raise ValueError("access_token must be a string")
        session_id, record = super().create(
            user_id,
            access_token=access_token,
            username=username,
            avatar=avatar,
        )
        self._sessions.pop(session_id, None)
        nonce = secrets.token_bytes(12)
        ciphertext = nonce + self._cipher.encrypt(
            nonce, access_token.encode("utf-8"), session_id.encode("utf-8")
        )
        try:
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO dashboard_sessions
                        (session_id, user_id, csrf_token, expires_at,
                         access_token_ciphertext, username, avatar)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        record.user_id,
                        record.csrf_token,
                        record.expires_at,
                        ciphertext,
                        record.username,
                        record.avatar,
                    ),
                )
        except Exception:
            self.revoke(session_id)
            raise
        return session_id, record

    def get(self, session_id: str | None) -> SessionRecord | None:
        if not isinstance(session_id, str) or not self._valid_session_id(session_id):
            return None
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT user_id, csrf_token, expires_at,
                       access_token_ciphertext, username, avatar
                FROM dashboard_sessions WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            if row[2] <= self._clock():
                connection.execute(
                    "DELETE FROM dashboard_sessions WHERE session_id = ?",
                    (session_id,),
                )
                return None
            try:
                ciphertext = bytes(row[3])
                access_token = self._cipher.decrypt(
                    ciphertext[:12],
                    ciphertext[12:],
                    session_id.encode("utf-8"),
                ).decode("utf-8")
            except Exception:
                connection.execute(
                    "DELETE FROM dashboard_sessions WHERE session_id = ?",
                    (session_id,),
                )
                return None
            return SessionRecord(
                user_id=row[0],
                csrf_token=row[1],
                expires_at=row[2],
                access_token=access_token,
                username=row[4],
                avatar=row[5],
            )

    def revoke(self, session_id: str | None) -> bool:
        if not isinstance(session_id, str) or not self._valid_session_id(session_id):
            return False
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM dashboard_sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    def revoke_user_sessions(self, user_id: str) -> int:
        if not isinstance(user_id, str) or not user_id.isdecimal():
            raise ValueError("user_id must be a Discord snowflake string")
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM dashboard_sessions WHERE user_id = ?",
                (user_id,),
            )
            return cursor.rowcount
