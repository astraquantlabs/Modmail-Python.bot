"""Pure per-guild security policy and decision helpers.

The balanced defaults are deliberately non-destructive: reaching the anti-nuke
threshold alerts staff but does not ban anyone unless a server owner explicitly
opts into high-confidence automatic bans.
"""
from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any


DEFAULT_SECURITY_POLICY = {
    "mode": "balanced",
    "nuke_threshold": 3,
    "nuke_window": 10,
    "trusted_users": [],
    "trusted_roles": [],
    "auto_ban": False,
    "containment_action": "none",
    "timeout_seconds": 600,
    "join_threshold": 8,
    "join_window": 15,
    "raid_duration": 600,
    "min_account_age_days": 7,
    "strike_window": 1800,
    "strike_steps": [[3, 600], [5, 3600], [8, 86400]],
}

_ALLOWED_MODES = {"monitor", "balanced"}
_ALLOWED_CONTAINMENT = {"none", "timeout"}
_ALLOWED_KEYS = frozenset(DEFAULT_SECURITY_POLICY)


def validate_security_policy(policy: Mapping[str, Any]) -> None:
    """Validate known policy fields without discarding forward-compatible keys."""
    if not isinstance(policy, Mapping):
        raise ValueError("security policy must be an object")

    mode = policy.get("mode", DEFAULT_SECURITY_POLICY["mode"])
    if not isinstance(mode, str) or mode not in _ALLOWED_MODES:
        raise ValueError("security mode must be 'monitor' or 'balanced'")

    for key, minimum, maximum in (
        ("nuke_threshold", 2, 20),
        ("nuke_window", 3, 60),
        ("timeout_seconds", 60, 86400),
        ("join_threshold", 2, 50),
        ("join_window", 5, 120),
        ("raid_duration", 60, 3600),
        ("min_account_age_days", 1, 30),
        ("strike_window", 60, 3600),
    ):
        value = policy.get(key, DEFAULT_SECURITY_POLICY[key])
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(f"{key} must be an integer between {minimum} and {maximum}")

    auto_ban = policy.get("auto_ban", DEFAULT_SECURITY_POLICY["auto_ban"])
    if type(auto_ban) is not bool:
        raise ValueError("auto_ban must be a boolean")

    containment = policy.get("containment_action", DEFAULT_SECURITY_POLICY["containment_action"])
    if not isinstance(containment, str) or containment not in _ALLOWED_CONTAINMENT:
        raise ValueError("containment_action must be 'none' or 'timeout'")

    steps = policy.get("strike_steps", DEFAULT_SECURITY_POLICY["strike_steps"])
    if not isinstance(steps, list) or not steps:
        raise ValueError("strike_steps must be a non-empty list of [threshold, duration] pairs")
    previous_threshold = 0
    for step in steps:
        if not isinstance(step, list) or len(step) != 2:
            raise ValueError("each strike_steps entry must contain a threshold and duration")
        threshold, duration = step
        if type(threshold) is not int or threshold <= previous_threshold:
            raise ValueError("strike thresholds must be strictly increasing positive integers")
        if type(duration) is not int or not 1 <= duration <= 86400:
            raise ValueError("strike durations must be integers between 1 and 86400 seconds")
        previous_threshold = threshold

    for key in ("trusted_users", "trusted_roles"):
        values = policy.get(key, DEFAULT_SECURITY_POLICY[key])
        if not isinstance(values, list):
            raise ValueError(f"{key} must be a list of IDs")
        if any(type(value) is not int or value <= 0 for value in values):
            raise ValueError(f"{key} must contain positive integer IDs")
        if len(values) != len(set(values)):
            raise ValueError(f"{key} must not contain duplicate IDs")


def get_security_policy(guild_settings: Mapping[str, Any]) -> dict:
    """Return a validated, detached policy view for one guild's settings."""
    stored = guild_settings.get("security", {})
    if not isinstance(stored, Mapping):
        raise ValueError("guild security settings must be an object")
    policy = copy.deepcopy(DEFAULT_SECURITY_POLICY)
    policy.update(copy.deepcopy(dict(stored)))
    validate_security_policy(policy)
    return policy


def update_security_policy(guild_settings: dict, **updates: Any) -> dict:
    """Atomically update known policy fields and return the resulting policy."""
    unknown = set(updates) - _ALLOWED_KEYS
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ValueError(f"unsupported security policy setting(s): {names}")

    current = get_security_policy(guild_settings)
    candidate = {**current, **copy.deepcopy(updates)}
    validate_security_policy(candidate)
    guild_settings["security"] = candidate
    return copy.deepcopy(candidate)


def is_trusted_actor(
    actor_id: int,
    role_ids: Sequence[int],
    policy: Mapping[str, Any],
    *,
    owner_ids: Sequence[int] = (),
    guild_owner_id: int | None = None,
    bot_id: int | None = None,
) -> bool:
    """Return whether an actor is a bot/server owner or explicitly trusted."""
    if type(actor_id) is not int:
        return False
    protected_ids = set(owner_ids)
    if guild_owner_id is not None:
        protected_ids.add(guild_owner_id)
    if bot_id is not None:
        protected_ids.add(bot_id)
    if actor_id in protected_ids:
        return True

    trusted_users = policy.get("trusted_users", ())
    trusted_roles = policy.get("trusted_roles", ())
    if actor_id in trusted_users:
        return True
    return any(type(role_id) is int and role_id in trusted_roles for role_id in role_ids)


def evaluate_security_event(
    policy: Mapping[str, Any],
    event_count: int,
    *,
    attribution_verified: bool,
    actor_protected: bool = False,
    actor_trusted: bool = False,
    high_confidence: bool = True,
) -> dict:
    """Choose an outcome without performing Discord side effects."""
    validate_security_policy(policy)
    if type(event_count) is not int or event_count < 0:
        raise ValueError("event_count must be a non-negative integer")
    if type(attribution_verified) is not bool or type(high_confidence) is not bool:
        raise ValueError("verification flags must be booleans")

    if not attribution_verified:
        return {"action": "ignore", "reason": "actor_attribution_unverified"}
    if actor_protected or actor_trusted:
        return {"action": "ignore", "reason": "actor_is_protected_or_trusted"}
    if event_count < policy["nuke_threshold"]:
        return {"action": "observe", "reason": "below_threshold"}
    if policy["mode"] == "monitor":
        return {"action": "alert", "reason": "monitor_mode_threshold"}
    if policy["auto_ban"] and high_confidence:
        return {"action": "ban", "reason": "explicit_high_confidence_opt_in"}
    if policy["containment_action"] == "timeout":
        return {
            "action": "contain",
            "reason": "threshold_reached",
            "containment": "timeout",
            "duration": policy["timeout_seconds"],
        }
    return {"action": "alert", "reason": "threshold_reached"}
