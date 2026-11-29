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

            self._migrate_old_format()
            if row is None:
                self.save()
        except Exception:
            self._connection.close()
            raise

    def save(self) -> None:
        """Commit a consistent JSON snapshot inside a SQLite write transaction."""
        with self._lock:
            payload = json.dumps(self.d, ensure_ascii=False, separators=(",", ":"))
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
            except Exception:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise

    def close(self) -> None:
        """Close the SQLite connection after the bot has stopped using storage."""
        with self._lock:
            self._connection.close()
