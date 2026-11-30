"""Optional SQLite-backed snapshot store with JSON import compatibility."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from bot.store import Store


class SQLiteStore(Store):
    """Persist the bot's existing state dictionary in a transactional SQLite row.

    The public state, guild() and save() interface matches the JSON Store so
    existing cogs do not need a storage rewrite. This is a single-process
    snapshot backend, not a multi-writer ORM.
    """

    def __init__(self, path: Path, *, legacy_path: Path | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._load_failed_unpreserved = False
        self.d = {
            "settings": {},
            "cases": [],
            "reminders": [],
            "jail": {},
            "mm_blocked": [],
            "afk": {},
            "giveaways": {},
            "security_events": [],
            "dashboard_config_history": [],
        }
        self._connection = sqlite3.connect(
            self.path, timeout=30, check_same_thread=False, isolation_level=None
        )
        try:
            self._connection.execute("PRAGMA busy_timeout = 30000")
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA synchronous = FULL")
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload TEXT NOT NULL
                )
                """
            )
            row = self._connection.execute(
                "SELECT payload FROM bot_state WHERE id = 1"
            ).fetchone()
            if row is not None:
                try:
                    loaded = json.loads(row[0])
                    if not isinstance(loaded, dict):
                        raise ValueError("SQLite state root must be a JSON object")
                    self._validate_loaded_data(loaded)
                except (TypeError, json.JSONDecodeError, ValueError) as exc:
                    raise ValueError(
                        f"invalid SQLite state payload in {self.path}; refusing to overwrite it"
                    ) from exc
                self.d.update(loaded)
            elif legacy_path is not None and Path(legacy_path).exists():
                # Load and validate directly rather than constructing Store:
                # Store performs an in-place legacy-format migration on disk.
                # This import must leave the original JSON file byte-for-byte intact.
                with Path(legacy_path).open(encoding="utf-8") as source:
                    legacy_data = json.load(source)
                if not isinstance(legacy_data, dict):
                    raise ValueError("legacy JSON state root must be an object")
                self._validate_loaded_data(legacy_data)
                self.d.update(legacy_data)

            self._last_saved_payload = row[0] if row is not None else None
            self._migrate_old_format()
            if row is None:
                self.save()
            self.integrity_check()
            self.backup()
        except Exception:
            self._connection.close()
            raise

    def save(self) -> None:
        """Commit a consistent JSON snapshot inside a SQLite write transaction."""
        with self._lock:
            payload = json.dumps(self.d, ensure_ascii=False, separators=(",", ":"))
            if payload == self._last_saved_payload:
                return
            try:
                self._connection.execute("BEGIN IMMEDIATE")
                self._connection.execute(
                    """
                    INSERT INTO bot_state (id, payload) VALUES (1, ?)
                    ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
                    """,
                    (payload,),
                )
                self._connection.execute("COMMIT")
                self._last_saved_payload = payload
            except Exception:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise

    def integrity_check(self) -> bool:
        """Run SQLite's page/index integrity check and validate its state payload."""
        with self._lock:
            rows = self._connection.execute("PRAGMA integrity_check").fetchall()
            if rows != [("ok",)]:
                details = "; ".join(str(row[0]) for row in rows)
                raise RuntimeError(f"SQLite integrity check failed: {details}")
            row = self._connection.execute(
                "SELECT payload FROM bot_state WHERE id = 1"
            ).fetchone()
            if row is not None:
                loaded = json.loads(row[0])
                if not isinstance(loaded, dict):
                    raise RuntimeError("SQLite state payload root is not an object")
                self._validate_loaded_data(loaded)
            return True

    def backup(self, backup_dir: Path | None = None, *, keep: int = 7) -> Path:
        """Create a transactionally consistent SQLite backup using SQLite's backup API."""
        from datetime import datetime, timezone

        if type(keep) is not int or keep < 1:
            raise ValueError("keep must be a positive integer")
        with self._lock:
            directory = Path(backup_dir) if backup_dir is not None else self.path.parent / "backups"
            directory.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
            destination = directory / f"{self.path.name}.backup-{stamp}"
            target = sqlite3.connect(destination)
            try:
                self._connection.backup(target)
            except Exception:
                target.close()
                destination.unlink(missing_ok=True)
                raise
            else:
                target.close()
            backups = sorted(directory.glob(f"{self.path.name}.backup-*"), key=lambda item: item.name)
            for old in backups[:-keep]:
                old.unlink()
            return destination

    def stats(self) -> dict:
        """Return SQLite file, page, journal and collection-size diagnostics."""
        with self._lock:
            collections = {
                key: len(value) for key, value in self.d.items()
                if isinstance(value, (dict, list))
            }
            page_count = self._connection.execute("PRAGMA page_count").fetchone()[0]
            freelist_count = self._connection.execute("PRAGMA freelist_count").fetchone()[0]
            journal_mode = self._connection.execute("PRAGMA journal_mode").fetchone()[0]
            return {
                "backend": "sqlite",
                "path": str(self.path),
                "size_bytes": self.path.stat().st_size if self.path.is_file() else 0,
                "guilds": len(self.d.get("settings", {})),
                "collections": collections,
                "page_count": page_count,
                "freelist_count": freelist_count,
                "journal_mode": journal_mode.lower(),
            }

    def maintenance(self) -> dict:
        """Run SQLite's planner optimization and a non-blocking WAL checkpoint."""
        with self._lock:
            self._connection.execute("PRAGMA optimize")
            checkpoint = self._connection.execute(
                "PRAGMA wal_checkpoint(PASSIVE)"
            ).fetchone()
            return {"optimized": True, "checkpoint": tuple(checkpoint)}

    def close(self) -> None:
        """Close the SQLite connection after the bot has stopped using storage."""
        with self._lock:
            self._connection.close()
