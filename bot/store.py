"""Tiny JSON-file storage with atomic writes (no database needed)."""
from __future__ import annotations

import copy
import json
from datetime import datetime
import logging
import os
import tempfile
import threading
import time
from pathlib import Path

from bot.config import AUTOMOD_FEATURES
from bot.services.security_policy import DEFAULT_SECURITY_POLICY, validate_security_policy
from bot.services.programming.limits import DEFAULT_PROGRAMMING_SETTINGS, validate_programming_settings

log = logging.getLogger(__name__)

GUILD_DEFAULTS = {
    "staff_role": None, "trusted_role": None,
    "mod_log": None, "msg_log": None,
    "mm_category": None, "mm_log": None, "mm_threads": {},
    "bait_channel": None, "welcome_channel": None, "welcome_text": None,
    "subs": [],
    "automod": {f: True for f in AUTOMOD_FEATURES},
    "link_allow": [], "words": [], "perm_warned": [],
    "starboard_channel": None, "starboard_emoji": "⭐", "starboard_threshold": 3,
    "starboard_posts": {}, "suggestion_channel": None, "self_roles": [], "staff_permissions": {},
    "security": copy.deepcopy(DEFAULT_SECURITY_POLICY),
    "programming": copy.deepcopy(DEFAULT_PROGRAMMING_SETTINGS),
}


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._load_failed_unpreserved = False
        self.d: dict = {"settings": {}, "cases": [], "reminders": [], "jail": {},
                        "mm_blocked": [], "afk": {}, "giveaways": {}, "security_events": [],
                        "dashboard_config_history": []}
        if self.path.exists():
            try:
                with self.path.open(encoding="utf-8") as f:
                    loaded = json.load(f)
                if not isinstance(loaded, dict):
                    raise ValueError("data file root must be a JSON object")
                self._validate_loaded_data(loaded)
                self.d.update(loaded)
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
                # Preserve the original bytes: a later save must never silently
                # replace an unreadable data file with empty defaults.
                backup = self.path.with_name(f"{self.path.name}.corrupt-{time.time_ns()}")
                try:
                    self.path.replace(backup)
                    log.exception("could not load data file; preserved it as %s", backup)
                except OSError:
                    self._load_failed_unpreserved = True
                    log.exception("could not load or preserve data file %s", self.path)
        self._last_saved_payload = json.dumps(self.d, ensure_ascii=False, separators=(",", ":")) if self.path.is_file() else None
        self._migrate_old_format()
        if self.path.is_file() and not self._load_failed_unpreserved:
            try:
                self.backup()
            except OSError:
                log.exception("could not create automatic startup backup for %s", self.path)

    @staticmethod
    def _validate_loaded_data(loaded: dict) -> None:
        """Reject malformed known collections before they can break commands.

        Unknown keys are retained for forward compatibility. Missing keys are
        supplied by the defaults in ``__init__``.
        """
        expected = {
            "settings": dict,
            "cases": list,
            "reminders": list,
            "jail": dict,
            "mm_blocked": list,
            "afk": dict,
            "giveaways": dict,
            "security_events": list,
            "dashboard_config_history": list,
            # Legacy single-file fields are still accepted, but must retain
            # their documented mapping shapes for migration to be safe.
            "staff_role": dict,
            "modmail": (dict, type(None)),
            "sub_roles": dict,
        }
        for key, expected_type in expected.items():
            if key in loaded and not isinstance(loaded[key], expected_type):
                expected_name = (" or ".join(t.__name__ for t in expected_type)
                                 if isinstance(expected_type, tuple) else expected_type.__name__)
                raise ValueError(f"data file field {key!r} must be {expected_name}")

        for index, event in enumerate(loaded.get("security_events", [])):
            if (
                not isinstance(event, dict)
                or type(event.get("guild")) is not int
                or event["guild"] <= 0
                or not isinstance(event.get("action"), str)
            ):
                raise ValueError(f"security_events entry {index} is malformed")

        for index, event in enumerate(loaded.get("dashboard_config_history", [])):
            if (
                not isinstance(event, dict)
                or type(event.get("guild_id")) is not int
                or event["guild_id"] <= 0
                or not isinstance(event.get("actor_id"), str)
                or not event["actor_id"].isdecimal()
                or not isinstance(event.get("changed_fields"), list)
                or not event["changed_fields"]
                or any(
                    not isinstance(field, str)
                    or not field.startswith("automod.")
                    or field.partition(".")[2] not in AUTOMOD_FEATURES
                    for field in event["changed_fields"]
                )
                or not isinstance(event.get("timestamp"), str)
            ):
                raise ValueError(f"dashboard_config_history entry {index} is malformed")
            try:
                timestamp = datetime.fromisoformat(event["timestamp"])
            except ValueError:
                raise ValueError(
                    f"dashboard_config_history entry {index} has an invalid timestamp"
                ) from None
            if timestamp.tzinfo is None:
                raise ValueError(
                    f"dashboard_config_history entry {index} timestamp must include a timezone"
                )

        settings = loaded.get("settings", {})
        guild_collection_types = {
            "automod": dict,
            "mm_threads": dict,
            "subs": list,
            "link_allow": list,
            "words": list,
            "perm_warned": list,
            "starboard_posts": dict,
            "self_roles": list,
            "staff_permissions": dict,
            "security": dict,
            "programming": dict,
        }
        for guild_id, guild_settings in settings.items():
            if not isinstance(guild_settings, dict):
                raise ValueError(f"settings for guild {guild_id!r} must be an object")
            for key, expected_type in guild_collection_types.items():
                if key in guild_settings and not isinstance(guild_settings[key], expected_type):
                    raise ValueError(
                        f"settings field {key!r} for guild {guild_id!r} "
                        f"must be {expected_type.__name__}"
                    )
            if "security" in guild_settings:
                validate_security_policy(guild_settings["security"])
            if "programming" in guild_settings:
                validate_programming_settings(guild_settings["programming"])
            staff_permissions = guild_settings.get("staff_permissions", {})
            for category, role_ids in staff_permissions.items():
                if not isinstance(category, str) or not isinstance(role_ids, list):
                    raise ValueError(f"staff_permissions for guild {guild_id!r} must map categories to role ID lists")
                if any(type(role_id) is not int or role_id <= 0 for role_id in role_ids):
                    raise ValueError(f"staff_permissions for guild {guild_id!r} contains an invalid role ID")
                if len(role_ids) != len(set(role_ids)):
                    raise ValueError(f"staff_permissions for guild {guild_id!r} contains duplicate role IDs")
            scalar_types = {"starboard_channel": (int, type(None)),
                            "starboard_emoji": str, "starboard_threshold": int,
                            "suggestion_channel": (int, type(None))}
            for key, expected_type in scalar_types.items():
                value = guild_settings.get(key)
                if key in guild_settings:
                    valid_type = type(value) in expected_type if isinstance(expected_type, tuple) else type(value) is expected_type
                    if not valid_type:
                        raise ValueError(f"settings field {key!r} for guild {guild_id!r} has an invalid type")
                if key in guild_settings and key in {"starboard_channel", "suggestion_channel"} and value is not None and value <= 0:
                    raise ValueError(f"settings field {key!r} for guild {guild_id!r} must be a positive ID")
            if "starboard_threshold" in guild_settings and not 1 <= guild_settings["starboard_threshold"] <= 50:
                raise ValueError(f"starboard_threshold for guild {guild_id!r} must be between 1 and 50")

    def _migrate_old_format(self) -> None:
        """Understands the data file written by the old single-file app.py."""
        d = self.d
        if "staff_role" not in d and "modmail" not in d and "sub_roles" not in d:
            return
        for gid, rid in d.pop("staff_role", {}).items():
            self.guild(gid)["staff_role"] = rid
        mm = d.pop("modmail", {}) or {}
        if mm.get("guild"):
            g = self.guild(mm["guild"])
            g["mm_category"], g["mm_log"] = mm.get("category") or None, mm.get("log") or None
        for gid, ids in d.pop("sub_roles", {}).items():
            self.guild(gid)["subs"] = list(ids)
        self.save()

    def guild(self, guild_id) -> dict:
        """Per-guild settings, with independent defaults filled in safely."""
        with self._lock:
            s = self.d["settings"].setdefault(str(guild_id), {})
            for k, v in GUILD_DEFAULTS.items():
                if k not in s:
                    s[k] = copy.deepcopy(v)
            for k, v in GUILD_DEFAULTS["automod"].items():
                s["automod"].setdefault(k, v)
            s.setdefault("programming", copy.deepcopy(DEFAULT_PROGRAMMING_SETTINGS))
            for k, v in DEFAULT_PROGRAMMING_SETTINGS.items():
                s["programming"].setdefault(k, copy.deepcopy(v))
            return s

    def integrity_check(self) -> bool:
        """Validate the current in-memory snapshot before it is persisted."""
        with self._lock:
            self._validate_loaded_data(self.d)
            json.dumps(self.d, ensure_ascii=False)
            return True

    def backup(self, backup_dir: Path | None = None, *, keep: int = 7) -> Path:
        """Create an atomic, timestamped copy and retain only the newest backups."""
        import shutil
        from datetime import datetime, timezone

        if type(keep) is not int or keep < 1:
            raise ValueError("keep must be a positive integer")
        with self._lock:
            if not self.path.is_file():
                raise FileNotFoundError(f"storage file does not exist: {self.path}")
            directory = Path(backup_dir) if backup_dir is not None else self.path.parent / "backups"
            directory.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
            destination = directory / f"{self.path.name}.backup-{stamp}"
            fd, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=directory)
            try:
                with os.fdopen(fd, "wb") as target, self.path.open("rb") as source:
                    shutil.copyfileobj(source, target)
                    target.flush()
                    os.fsync(target.fileno())
                os.replace(temporary, destination)
            except Exception:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
                raise
            backups = sorted(directory.glob(f"{self.path.name}.backup-*"), key=lambda item: item.name)
            for old in backups[:-keep]:
                old.unlink()
            return destination

    def save(self) -> None:
        """Atomically persist data without sharing a fixed temporary filename.

        The lock protects concurrent saves from this Store instance. The unique
        temporary file prevents collisions with stale files or other instances.
        """
        with self._lock:
            if self._load_failed_unpreserved:
                raise RuntimeError(
                    f"refusing to overwrite unreadable data file {self.path}; "
                    "restore or move the original file first"
                )
            payload = json.dumps(self.d, ensure_ascii=False, separators=(",", ":"))
            if payload == self._last_saved_payload:
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp",
                                            dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(payload)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_name, self.path)
                self._last_saved_payload = payload
            except Exception:
                try:
                    os.unlink(tmp_name)
                except FileNotFoundError:
                    pass
                raise


    def stats(self) -> dict:
        """Return lightweight storage and collection-size diagnostics."""
        with self._lock:
            collections = {
                key: len(value) for key, value in self.d.items()
                if isinstance(value, (dict, list))
            }
            return {
                "backend": "json",
                "path": str(self.path),
                "size_bytes": self.path.stat().st_size if self.path.is_file() else 0,
                "guilds": len(self.d.get("settings", {})),
                "collections": collections,
            }
