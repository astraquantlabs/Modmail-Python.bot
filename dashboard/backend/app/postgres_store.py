"""PostgreSQL-backed shared persistence adapters for the dashboard control plane.

Use one PostgreSQL database for installation credentials, guild ownership,
agent replay nonces, OAuth state and encrypted browser sessions. Table names
are namespaced per deployment with a strictly validated prefix.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import hmac
import re
import secrets
import time
import uuid

from .installations import InstallationAccessError, InstallationCredential, SQLiteInstallationRegistry
from .replay_store import SQLiteNonceStore
from .security.oauth import OAuthStateError
from .security.sessions import SessionRecord, SessionStore


_PREFIX_RE = re.compile(r"^[a-z][a-z0-9_]{0,30}$")


def _validate_prefix(value: str) -> str:
    if not isinstance(value, str) or not _PREFIX_RE.fullmatch(value):
        raise ValueError("table_prefix must start with a lowercase letter and contain only lowercase letters, digits, or underscores (maximum 31 characters).")
    return value


class _PostgresAdapter:
    def __init__(self, database_url: str, *, table_prefix: str = "dashboard"):
        if not isinstance(database_url, str) or not database_url.startswith(("postgres://", "postgresql://")):
            raise ValueError("A PostgreSQL connection URL is required.")
        self.database_url = database_url
        self.table_prefix = _validate_prefix(table_prefix)

    def _connect(self):
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("PostgreSQL support requires psycopg[binary].") from exc
        return psycopg.connect(self.database_url)


class PostgresNonceStore(_PostgresAdapter):
    """Atomic, installation-scoped replay protection shared across API hosts."""

    def __init__(self, database_url: str, *, table_prefix: str = "dashboard"):
        super().__init__(database_url, table_prefix=table_prefix)
        self.table = f"{self.table_prefix}_agent_nonces"
        with self._connect() as connection:
            connection.execute(
                f"""CREATE TABLE IF NOT EXISTS {self.table} (
                    installation_id TEXT NOT NULL,
                    nonce TEXT NOT NULL,
                    expires_at BIGINT NOT NULL,
                    PRIMARY KEY (installation_id, nonce)
                )"""
            )
            connection.execute(
                f"CREATE INDEX IF NOT EXISTS {self.table}_expiry_idx ON {self.table} (expires_at)"
            )

    def consume_nonce(
        self,
        installation_id: str,
        nonce: str,
        *,
        expires_at: int,
        now: int | None = None,
    ) -> bool:
        current_time = int(time.time()) if now is None else now
        SQLiteNonceStore._validate(installation_id, nonce, expires_at, current_time)
        with self._connect() as connection:
            connection.execute(
                f"DELETE FROM {self.table} WHERE expires_at <= %s",
                (current_time,),
            )
            cursor = connection.execute(
                f"""INSERT INTO {self.table} (installation_id, nonce, expires_at)
                    VALUES (%s, %s, %s) ON CONFLICT (installation_id, nonce) DO NOTHING""",
                (installation_id, nonce, expires_at),
            )
            return cursor.rowcount == 1


class PostgresOAuthStateStore(_PostgresAdapter):
    """Digest-only, expiring, atomic one-time OAuth state shared across hosts."""

    def __init__(
        self,
        database_url: str,
        ttl_seconds: int = 600,
        clock=time.time,
        *,
        table_prefix: str = "dashboard",
    ):
        super().__init__(database_url, table_prefix=table_prefix)
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or ttl_seconds < 1:
            raise ValueError("ttl_seconds must be a positive integer")
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self.table = f"{self.table_prefix}_oauth_states"
        with self._connect() as connection:
            connection.execute(
                f"""CREATE TABLE IF NOT EXISTS {self.table} (
                    state_digest TEXT PRIMARY KEY,
                    expires_at DOUBLE PRECISION NOT NULL
                )"""
            )
            connection.execute(
                f"CREATE INDEX IF NOT EXISTS {self.table}_expiry_idx ON {self.table} (expires_at)"
            )

    @staticmethod
    def _digest(state: str) -> str:
        return hashlib.sha256(state.encode("utf-8")).hexdigest()

    def issue(self) -> str:
        state = secrets.token_urlsafe(32)
        now = self._clock()
        with self._connect() as connection:
            connection.execute(
                f"DELETE FROM {self.table} WHERE expires_at <= %s", (now,)
            )
            connection.execute(
                f"INSERT INTO {self.table} (state_digest, expires_at) VALUES (%s, %s)",
                (self._digest(state), now + self._ttl_seconds),
            )
        return state

    def consume(self, state: str) -> bool:
        if not isinstance(state, str) or not state:
            raise OAuthStateError("OAuth state is required.")
        with self._connect() as connection:
            cursor = connection.execute(
                f"DELETE FROM {self.table} WHERE state_digest = %s AND expires_at > %s",
                (self._digest(state), self._clock()),
            )
            return cursor.rowcount == 1


class PostgresInstallationRegistry(_PostgresAdapter):
    """Shared installation registry with owner-scoped credential management."""

    def __init__(self, database_url: str, *, table_prefix: str = "dashboard"):
        super().__init__(database_url, table_prefix=table_prefix)
        self.installations_table = f"{self.table_prefix}_installations"
        self.guilds_table = f"{self.table_prefix}_installation_guilds"
        with self._connect() as connection:
            connection.execute(
                f"""CREATE TABLE IF NOT EXISTS {self.installations_table} (
                    installation_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
                    created_at BIGINT NOT NULL,
                    updated_at BIGINT NOT NULL,
                    revoked_at BIGINT
                )"""
            )
            connection.execute(
                f"""CREATE TABLE IF NOT EXISTS {self.guilds_table} (
                    installation_id TEXT NOT NULL REFERENCES {self.installations_table}(installation_id) ON DELETE CASCADE,
                    guild_id TEXT NOT NULL,
                    PRIMARY KEY (installation_id, guild_id)
                )"""
            )
            connection.execute(
                f"CREATE INDEX IF NOT EXISTS {self.installations_table}_owner_idx ON {self.installations_table} (owner_user_id, status)"
            )
            connection.execute(
                f"CREATE INDEX IF NOT EXISTS {self.guilds_table}_guild_idx ON {self.guilds_table} (guild_id)"
            )

    @staticmethod
    def _validate_snowflake(value: str, label: str) -> str:
        return SQLiteInstallationRegistry._validate_snowflake(value, label)

    @staticmethod
    def _token_hash(token: str) -> str:
        return SQLiteInstallationRegistry._token_hash(token)

    @staticmethod
    def _new_token() -> str:
        return secrets.token_urlsafe(32)

    def _require_owner(self, connection, installation_id: str, owner_user_id: str) -> None:
        row = connection.execute(
            f"SELECT status FROM {self.installations_table} WHERE installation_id = %s AND owner_user_id = %s FOR UPDATE",
            (installation_id, owner_user_id),
        ).fetchone()
        if row is None or row[0] != "active":
            raise InstallationAccessError("Installation is unavailable or not owned by this user.")

    def register(self, *, owner_user_id: str) -> InstallationCredential:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        installation_id = uuid.uuid4().hex
        token = self._new_token()
        now = int(time.time())
        with self._connect() as connection:
            connection.execute(
                f"""INSERT INTO {self.installations_table}
                    (installation_id, owner_user_id, token_hash, status, created_at, updated_at)
                    VALUES (%s, %s, %s, 'active', %s, %s)""",
                (installation_id, owner, self._token_hash(token), now, now),
            )
        return InstallationCredential(installation_id, token)

    def authenticate(self, installation_id: str, agent_token: str) -> bool:
        if not isinstance(installation_id, str) or not installation_id:
            return False
        try:
            candidate_hash = self._token_hash(agent_token)
        except ValueError:
            return False
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT token_hash FROM {self.installations_table} WHERE installation_id = %s AND status = 'active'",
                (installation_id,),
            ).fetchone()
        stored_hash = row[0] if row else "0" * 64
        return bool(row) and hmac.compare_digest(stored_hash, candidate_hash)

    def rotate_credential(self, installation_id: str, *, owner_user_id: str) -> InstallationCredential:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        token = self._new_token()
        now = int(time.time())
        with self._connect() as connection:
            self._require_owner(connection, installation_id, owner)
            connection.execute(
                f"UPDATE {self.installations_table} SET token_hash = %s, updated_at = %s WHERE installation_id = %s",
                (self._token_hash(token), now, installation_id),
            )
        return InstallationCredential(installation_id, token)

    def revoke(self, installation_id: str, *, owner_user_id: str) -> None:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        now = int(time.time())
        with self._connect() as connection:
            self._require_owner(connection, installation_id, owner)
            connection.execute(
                f"UPDATE {self.installations_table} SET status = 'revoked', token_hash = %s, updated_at = %s, revoked_at = %s WHERE installation_id = %s",
                (secrets.token_hex(32), now, now, installation_id),
            )
            connection.execute(
                f"DELETE FROM {self.guilds_table} WHERE installation_id = %s",
                (installation_id,),
            )

    def replace_guilds(self, installation_id: str, *, owner_user_id: str, guild_ids: list[str]) -> None:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        validated = self._validated_guilds(guild_ids)
        with self._connect() as connection:
            self._require_owner(connection, installation_id, owner)
            connection.execute(f"DELETE FROM {self.guilds_table} WHERE installation_id = %s", (installation_id,))
            connection.cursor().executemany(
                f"INSERT INTO {self.guilds_table} (installation_id, guild_id) VALUES (%s, %s)",
                [(installation_id, guild_id) for guild_id in validated],
            )

    def list_owned(self, *, owner_user_id: str) -> list[dict[str, object]]:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT installation_id, status, created_at FROM {self.installations_table} WHERE owner_user_id = %s ORDER BY created_at DESC, installation_id",
                (owner,),
            ).fetchall()
        return [
            {"installation_id": row[0], "status": row[1], "created_at": row[2]}
            for row in rows
        ]

    def replace_agent_guilds(self, installation_id: str, *, guild_ids: list[str]) -> None:
        validated = self._validated_guilds(guild_ids)
        with self._connect() as connection:
            active = connection.execute(
                f"SELECT 1 FROM {self.installations_table} WHERE installation_id = %s AND status = 'active' FOR UPDATE",
                (installation_id,),
            ).fetchone()
            if active is None:
                raise InstallationAccessError("Installation is unavailable.")
            connection.execute(f"DELETE FROM {self.guilds_table} WHERE installation_id = %s", (installation_id,))
            connection.cursor().executemany(
                f"INSERT INTO {self.guilds_table} (installation_id, guild_id) VALUES (%s, %s)",
                [(installation_id, guild_id) for guild_id in validated],
            )

    @classmethod
    def _validated_guilds(cls, guild_ids: list[str]) -> list[str]:
        if not isinstance(guild_ids, list):
            raise ValueError("Guild IDs must be provided as a list.")
        validated = [cls._validate_snowflake(guild_id, "Guild ID") for guild_id in guild_ids]
        if len(validated) != len(set(validated)):
            raise ValueError("Guild IDs must not contain duplicates.")
        return validated

    def installation_for_guild(self, guild_id: str) -> str | None:
        try:
            guild = self._validate_snowflake(guild_id, "Guild ID")
        except ValueError:
            return None
        with self._connect() as connection:
            rows = connection.execute(
                f"""SELECT guilds.installation_id FROM {self.guilds_table} AS guilds
                    JOIN {self.installations_table} AS installations
                      ON installations.installation_id = guilds.installation_id
                    WHERE guilds.guild_id = %s AND installations.status = 'active'
                    ORDER BY guilds.installation_id LIMIT 2""",
                (guild,),
            ).fetchall()
        return rows[0][0] if len(rows) == 1 else None

    def can_access_guild(self, installation_id: str, guild_id: str) -> bool:
        try:
            guild = self._validate_snowflake(guild_id, "Guild ID")
        except ValueError:
            return False
        with self._connect() as connection:
            row = connection.execute(
                f"""SELECT 1 FROM {self.guilds_table} AS guilds
                    JOIN {self.installations_table} AS installations
                      ON installations.installation_id = guilds.installation_id
                    WHERE guilds.installation_id = %s AND guilds.guild_id = %s
                      AND installations.status = 'active'""",
                (installation_id, guild),
            ).fetchone()
        return row is not None


class PostgresSessionStore(SessionStore, _PostgresAdapter):
    """Shared signed sessions with AES-GCM encrypted Discord OAuth access tokens."""

    def __init__(
        self,
        database_url: str,
        ttl_seconds: int = 3600,
        clock=time.time,
        *,
        session_secret: str | bytes | None = None,
        csrf_secret: str | bytes | None = None,
        table_prefix: str = "dashboard",
    ):
        _PostgresAdapter.__init__(self, database_url, table_prefix=table_prefix)
        SessionStore.__init__(
            self, ttl_seconds, clock,
            session_secret=session_secret, csrf_secret=csrf_secret,
        )
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        self.table = f"{self.table_prefix}_sessions"
        key = hashlib.sha256(
            b"programming-bot-dashboard-session-encryption\x00" + self._session_secret
        ).digest()
        self._cipher = AESGCM(key)
        with self._connect() as connection:
            connection.execute(
                f"""CREATE TABLE IF NOT EXISTS {self.table} (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    csrf_token TEXT NOT NULL,
                    expires_at DOUBLE PRECISION NOT NULL,
                    access_token_ciphertext BYTEA NOT NULL,
                    username TEXT,
                    avatar TEXT
                )"""
            )
            connection.execute(
                f"CREATE INDEX IF NOT EXISTS {self.table}_expiry_idx ON {self.table} (expires_at)"
            )

    @contextmanager
    def _connection(self):
        with self._connect() as connection:
            yield connection

    def _purge_expired(self, now: float) -> None:
        with self._connect() as connection:
            connection.execute(f"DELETE FROM {self.table} WHERE expires_at <= %s", (now,))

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
        session_id, record = SessionStore.create(
            self, user_id, access_token=access_token, username=username, avatar=avatar
        )
        self._sessions.pop(session_id, None)
        nonce = secrets.token_bytes(12)
        ciphertext = nonce + self._cipher.encrypt(
            nonce, access_token.encode("utf-8"), session_id.encode("utf-8")
        )
        with self._connect() as connection:
            connection.execute(
                f"""INSERT INTO {self.table}
                    (session_id, user_id, csrf_token, expires_at,
                     access_token_ciphertext, username, avatar)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (session_id, record.user_id, record.csrf_token, record.expires_at,
                 ciphertext, record.username, record.avatar),
            )
        return session_id, record

    def get(self, session_id: str | None) -> SessionRecord | None:
        if not isinstance(session_id, str) or not self._valid_session_id(session_id):
            return None
        with self._connect() as connection:
            row = connection.execute(
                f"""SELECT user_id, csrf_token, expires_at,
                    access_token_ciphertext, username, avatar
                    FROM {self.table} WHERE session_id = %s""",
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            if row[2] <= self._clock():
                connection.execute(f"DELETE FROM {self.table} WHERE session_id = %s", (session_id,))
                return None
            try:
                ciphertext = bytes(row[3])
                access_token = self._cipher.decrypt(
                    ciphertext[:12], ciphertext[12:], session_id.encode("utf-8")
                ).decode("utf-8")
            except Exception:
                connection.execute(f"DELETE FROM {self.table} WHERE session_id = %s", (session_id,))
                return None
            return SessionRecord(
                user_id=row[0], csrf_token=row[1], expires_at=row[2],
                access_token=access_token, username=row[4], avatar=row[5],
            )

    def revoke(self, session_id: str | None) -> bool:
        if not isinstance(session_id, str) or not self._valid_session_id(session_id):
            return False
        with self._connect() as connection:
            cursor = connection.execute(f"DELETE FROM {self.table} WHERE session_id = %s", (session_id,))
            return cursor.rowcount > 0

    def revoke_user_sessions(self, user_id: str) -> int:
        if not isinstance(user_id, str) or not user_id.isdecimal():
            raise ValueError("user_id must be a Discord snowflake string")
        with self._connect() as connection:
            cursor = connection.execute(f"DELETE FROM {self.table} WHERE user_id = %s", (user_id,))
            return cursor.rowcount
