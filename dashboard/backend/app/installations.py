"""Persistent registration, credential rotation and guild scoping for bot agents.

This SQLite adapter is intended for a single control-plane deployment or processes
sharing one SQLite file. Multi-node hosted deployments should use the equivalent
transactional PostgreSQL adapter before horizontal scaling.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import secrets
import sqlite3
import time
import uuid
from pathlib import Path


class InstallationAccessError(PermissionError):
    """Raised when a caller does not own or cannot administer an installation."""


@dataclass(frozen=True)
class InstallationCredential:
    """One-time credential response; the raw agent token is never persisted."""

    installation_id: str
    agent_token: str


class SQLiteInstallationRegistry:
    """Store installation ownership, hashed credentials and guild authorization."""

    def __init__(self, database: str | Path, *, timeout_seconds: float = 5.0) -> None:
        if str(database) == ":memory:":
            raise ValueError("Installation registry must use a persistent SQLite database file.")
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
                CREATE TABLE IF NOT EXISTS dashboard_installations (
                    installation_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dashboard_installation_guilds (
                    installation_id TEXT NOT NULL,
                    guild_id TEXT NOT NULL,
                    PRIMARY KEY (installation_id, guild_id),
                    FOREIGN KEY (installation_id)
                        REFERENCES dashboard_installations (installation_id)
                        ON DELETE CASCADE
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_dashboard_installations_owner "
                "ON dashboard_installations (owner_user_id, status)"
            )
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, timeout=self.timeout_seconds, isolation_level=None)
        connection.execute(f"PRAGMA busy_timeout = {int(self.timeout_seconds * 1000)}")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _validate_snowflake(value: str, label: str) -> str:
        if not isinstance(value, str) or not value.isdecimal() or int(value) <= 0:
            raise ValueError(f"{label} must be a positive Discord snowflake string.")
        return value

    @classmethod
    def _token_hash(cls, token: str) -> str:
        if not isinstance(token, str) or len(token) < 32:
            raise ValueError("Agent token is malformed.")
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _new_token() -> str:
        return secrets.token_urlsafe(32)

    @staticmethod
    def _require_owner(connection: sqlite3.Connection, installation_id: str, owner_user_id: str):
        row = connection.execute(
            "SELECT status FROM dashboard_installations "
            "WHERE installation_id = ? AND owner_user_id = ?",
            (installation_id, owner_user_id),
        ).fetchone()
        if row is None or row[0] != "active":
            raise InstallationAccessError("Installation is unavailable or not owned by this user.")

    def register(self, *, owner_user_id: str) -> InstallationCredential:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        installation_id = uuid.uuid4().hex
        token = self._new_token()
        token_hash = self._token_hash(token)
        now = int(time.time())
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO dashboard_installations
                    (installation_id, owner_user_id, token_hash, status, created_at, updated_at)
                VALUES (?, ?, ?, 'active', ?, ?)
                """,
                (installation_id, owner, token_hash, now, now),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return InstallationCredential(installation_id, token)

    def authenticate(self, installation_id: str, agent_token: str) -> bool:
        if not isinstance(installation_id, str) or not installation_id:
            return False
        try:
            candidate_hash = self._token_hash(agent_token)
        except ValueError:
            return False
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT token_hash FROM dashboard_installations "
                "WHERE installation_id = ? AND status = 'active'",
                (installation_id,),
            ).fetchone()
        finally:
            connection.close()
        stored_hash = row[0] if row else "0" * 64
        matches = hmac.compare_digest(stored_hash, candidate_hash)
        return bool(row) and matches

    def rotate_credential(self, installation_id: str, *, owner_user_id: str) -> InstallationCredential:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        token = self._new_token()
        token_hash = self._token_hash(token)
        now = int(time.time())
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._require_owner(connection, installation_id, owner)
            connection.execute(
                "UPDATE dashboard_installations SET token_hash = ?, updated_at = ? "
                "WHERE installation_id = ?",
                (token_hash, now, installation_id),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return InstallationCredential(installation_id, token)

    def revoke(self, installation_id: str, *, owner_user_id: str) -> None:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        now = int(time.time())
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._require_owner(connection, installation_id, owner)
            connection.execute(
                "UPDATE dashboard_installations "
                "SET status = 'revoked', token_hash = ?, updated_at = ?, revoked_at = ? "
                "WHERE installation_id = ?",
                (secrets.token_hex(32), now, now, installation_id),
            )
            connection.execute(
                "DELETE FROM dashboard_installation_guilds WHERE installation_id = ?",
                (installation_id,),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def replace_guilds(
        self,
        installation_id: str,
        *,
        owner_user_id: str,
        guild_ids: list[str],
    ) -> None:
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        if not isinstance(guild_ids, list):
            raise ValueError("Guild IDs must be provided as a list.")
        validated = [self._validate_snowflake(guild_id, "Guild ID") for guild_id in guild_ids]
        if len(validated) != len(set(validated)):
            raise ValueError("Guild IDs must not contain duplicates.")
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._require_owner(connection, installation_id, owner)
            connection.execute(
                "DELETE FROM dashboard_installation_guilds WHERE installation_id = ?",
                (installation_id,),
            )
            connection.executemany(
                "INSERT INTO dashboard_installation_guilds (installation_id, guild_id) VALUES (?, ?)",
                [(installation_id, guild_id) for guild_id in validated],
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def list_owned(self, *, owner_user_id: str) -> list[dict[str, object]]:
        """Return non-secret metadata for active and revoked owned installations."""
        owner = self._validate_snowflake(owner_user_id, "Owner user ID")
        connection = self._connect()
        try:
            rows = connection.execute(
                """
                SELECT installation_id, status, created_at
                FROM dashboard_installations
                WHERE owner_user_id = ?
                ORDER BY created_at DESC, installation_id
                """,
                (owner,),
            ).fetchall()
            return [
                {
                    "installation_id": row[0],
                    "status": row[1],
                    "created_at": row[2],
                }
                for row in rows
            ]
        finally:
            connection.close()

    def replace_agent_guilds(
        self, installation_id: str, *, guild_ids: list[str]
    ) -> None:
        """Refresh guild membership reported by an authenticated active agent."""
        if not isinstance(guild_ids, list):
            raise ValueError("Guild IDs must be provided as a list.")
        validated = [self._validate_snowflake(guild_id, "Guild ID") for guild_id in guild_ids]
        if len(validated) != len(set(validated)):
            raise ValueError("Guild IDs must not contain duplicates.")
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            active = connection.execute(
                "SELECT 1 FROM dashboard_installations "
                "WHERE installation_id = ? AND status = 'active'",
                (installation_id,),
            ).fetchone()
            if active is None:
                raise InstallationAccessError("Installation is unavailable.")
            connection.execute(
                "DELETE FROM dashboard_installation_guilds WHERE installation_id = ?",
                (installation_id,),
            )
            connection.executemany(
                "INSERT INTO dashboard_installation_guilds (installation_id, guild_id) VALUES (?, ?)",
                [(installation_id, guild_id) for guild_id in validated],
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def installation_for_guild(self, guild_id: str) -> str | None:
        """Return the active installation currently reporting a guild, if any."""
        try:
            guild = self._validate_snowflake(guild_id, "Guild ID")
        except ValueError:
            return None
        connection = self._connect()
        try:
            rows = connection.execute(
                """
                SELECT guilds.installation_id
                FROM dashboard_installation_guilds AS guilds
                JOIN dashboard_installations AS installations
                  ON installations.installation_id = guilds.installation_id
                WHERE guilds.guild_id = ? AND installations.status = 'active'
                ORDER BY installations.installation_id
                LIMIT 2
                """,
                (guild,),
            ).fetchall()
            # Never choose an arbitrary agent if duplicate reports make routing
            # ambiguous. An operator must resolve the duplicate installation.
            return rows[0][0] if len(rows) == 1 else None
        finally:
            connection.close()

    def can_access_guild(self, installation_id: str, guild_id: str) -> bool:
        try:
            guild = self._validate_snowflake(guild_id, "Guild ID")
        except ValueError:
            return False
        connection = self._connect()
        try:
            row = connection.execute(
                """
                SELECT 1
                FROM dashboard_installation_guilds AS guilds
                JOIN dashboard_installations AS installations
                  ON installations.installation_id = guilds.installation_id
                WHERE guilds.installation_id = ?
                  AND guilds.guild_id = ?
                  AND installations.status = 'active'
                """,
                (installation_id, guild),
            ).fetchone()
            return row is not None
        finally:
            connection.close()
