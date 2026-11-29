"""Guild access policy and bounded in-memory execution quotas."""
from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from dataclasses import dataclass


MIN_COOLDOWN_SECONDS = 5
MAX_COOLDOWN_SECONDS = 60
MAX_GUILD_QUOTA = 100
QUOTA_WINDOW_SECONDS = 3600
DEFAULT_PROGRAMMING_SETTINGS = {
    "runner_enabled": False,
    "access_mode": "staff",
    "allowed_role_ids": [],
    "code_blocks_enabled": False,
    "enabled_languages": ["python", "javascript", "c", "cpp", "java"],
    "cooldown_seconds": 10,
    "guild_quota": 50,
    "quota_window_seconds": QUOTA_WINDOW_SECONDS,
}
SUPPORTED_LANGUAGES = frozenset(DEFAULT_PROGRAMMING_SETTINGS["enabled_languages"])


def validate_programming_settings(settings: dict) -> None:
    """Validate persisted programming settings; absent keys are backward-compatible."""
    if not isinstance(settings, dict):
        raise ValueError("programming settings must be an object")
    for key in ("runner_enabled", "code_blocks_enabled"):
        if key in settings and type(settings[key]) is not bool:
            raise ValueError(f"programming.{key} must be a boolean")
    if "access_mode" in settings and (not isinstance(settings["access_mode"], str) or settings["access_mode"] not in {"everyone", "roles", "staff"}):
        raise ValueError("programming.access_mode must be everyone, roles or staff")
    if "allowed_role_ids" in settings:
        role_ids = settings["allowed_role_ids"]
        if (not isinstance(role_ids, list)
                or any(type(role_id) is not int or role_id <= 0 for role_id in role_ids)
                or len(role_ids) != len(set(role_ids))):
            raise ValueError("programming.allowed_role_ids must contain unique positive integer IDs")
    if "enabled_languages" in settings:
        languages = settings["enabled_languages"]
        if (not isinstance(languages, list)
                or any(not isinstance(language, str) or language not in SUPPORTED_LANGUAGES
                       for language in languages)
                or len(languages) != len(set(languages))):
            raise ValueError("programming.enabled_languages contains an unsupported or duplicate language")
    if "cooldown_seconds" in settings:
        value = settings["cooldown_seconds"]
        if type(value) is not int or not MIN_COOLDOWN_SECONDS <= value <= MAX_COOLDOWN_SECONDS:
            raise ValueError("programming.cooldown_seconds must be from 5 to 60")
    if "guild_quota" in settings:
        value = settings["guild_quota"]
        if type(value) is not int or not 1 <= value <= MAX_GUILD_QUOTA:
            raise ValueError("programming.guild_quota must be from 1 to 100")
    if "quota_window_seconds" in settings and settings["quota_window_seconds"] != QUOTA_WINDOW_SECONDS:
        raise ValueError("programming.quota_window_seconds is fixed at 3600 seconds")


def effective_limits(settings: dict | None = None) -> tuple[int, int, int]:
    """Return safe effective limits, clamping even malformed runtime mutations."""
    values = settings if isinstance(settings, dict) else {}
    cooldown = values.get("cooldown_seconds", DEFAULT_PROGRAMMING_SETTINGS["cooldown_seconds"])
    quota = values.get("guild_quota", DEFAULT_PROGRAMMING_SETTINGS["guild_quota"])
    if type(cooldown) is not int:
        cooldown = DEFAULT_PROGRAMMING_SETTINGS["cooldown_seconds"]
    if type(quota) is not int:
        quota = DEFAULT_PROGRAMMING_SETTINGS["guild_quota"]
    cooldown = max(MIN_COOLDOWN_SECONDS, min(MAX_COOLDOWN_SECONDS, cooldown))
    quota = max(1, min(MAX_GUILD_QUOTA, quota))
    return cooldown, quota, QUOTA_WINDOW_SECONDS


def has_execution_access(
    access_mode: str,
    *,
    user_id: int,
    owner_ids=(),
    is_guild_owner: bool = False,
    is_admin: bool = False,
    is_staff: bool = False,
    member_role_ids=(),
    allowed_role_ids=(),
) -> bool:
    """Evaluate access without importing Discord types, suitable for command adapters."""
    if user_id in owner_ids or is_guild_owner or is_admin:
        return True
    if access_mode == "everyone":
        return True
    if access_mode == "staff":
        return bool(is_staff)
    if access_mode == "roles":
        allowed = set(allowed_role_ids)
        return bool(allowed.intersection(member_role_ids))
    return False


@dataclass(frozen=True)
class LimitDecision:
    allowed: bool
    reason: str = ""
    retry_after: int = 0


class ExecutionLimiter:
    """Per-process cooldown and rolling guild quota; counters reset on restart."""

    def __init__(self, *, clock=time.monotonic):
        self._clock = clock
        self._user_last: dict[tuple[int, int], float] = {}
        self._guild_events: dict[int, deque[float]] = defaultdict(deque)

    def consume(self, guild_id: int, user_id: int, *, settings=None, now=None) -> LimitDecision:
        if type(guild_id) is not int or guild_id <= 0 or type(user_id) is not int or user_id <= 0:
            raise ValueError("guild_id and user_id must be positive integers")
        current = self._clock() if now is None else float(now)
        cooldown, quota, window = effective_limits(settings)
        user_key = (guild_id, user_id)
        previous = self._user_last.get(user_key)
        if previous is not None and current - previous < cooldown:
            return LimitDecision(False, "cooldown", max(1, math.ceil(cooldown - (current - previous))))

        events = self._guild_events[guild_id]
        while events and current - events[0] >= window:
            events.popleft()
        if len(events) >= quota:
            return LimitDecision(False, "guild_quota", max(1, math.ceil(window - (current - events[0]))))

        events.append(current)
        self._user_last[user_key] = current
        return LimitDecision(True)
