"""Tiny JSON-file storage with atomic writes (no database needed)."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from bot.config import AUTOMOD_FEATURES

log = logging.getLogger(__name__)

GUILD_DEFAULTS = {
    "staff_role": None, "trusted_role": None,
    "mod_log": None, "msg_log": None,
    "mm_category": None, "mm_log": None,
    "bait_channel": None, "welcome_channel": None, "welcome_text": None,
    "subs": [],
    "automod": {f: True for f in AUTOMOD_FEATURES},
    "link_allow": [], "words": [], "perm_warned": [],
}


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.d: dict = {"settings": {}, "cases": [], "reminders": [], "jail": {},
                        "mm_blocked": [], "afk": {}, "giveaways": {}}
        if self.path.exists():
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.d.update(json.load(f))
            except Exception:
                log.exception("could not load data file")
        self._migrate_old_format()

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
        """Per-guild settings, with defaults filled in."""
        s = self.d["settings"].setdefault(str(guild_id), {})
        for k, v in GUILD_DEFAULTS.items():
            if k not in s:
                s[k] = json.loads(json.dumps(v))
        for k, v in GUILD_DEFAULTS["automod"].items():
            s["automod"].setdefault(k, v)
        return s

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f)
        os.replace(tmp, self.path)
