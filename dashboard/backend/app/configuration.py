"""Validated, narrowly scoped dashboard configuration updates."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from bot.config import AUTOMOD_FEATURES


class ConfigurationUpdateError(ValueError):
    """Raised when a dashboard configuration update is outside the safe allowlist."""


def validate_automod_update(payload: object) -> dict[str, bool]:
    """Accept only an explicit map of known automod feature names to booleans."""
    if not isinstance(payload, dict) or set(payload) != {"automod"}:
        raise ConfigurationUpdateError("Only the automod settings section can be changed.")
    automod = payload["automod"]
    if not isinstance(automod, dict) or not automod:
        raise ConfigurationUpdateError("automod must be a non-empty object.")
    unknown = set(automod) - set(AUTOMOD_FEATURES)
    if unknown:
        raise ConfigurationUpdateError("Unknown automod feature.")
    if any(type(enabled) is not bool for enabled in automod.values()):
        raise ConfigurationUpdateError("Every automod feature value must be a boolean.")
    return dict(automod)


def apply_automod_update(store: object, guild_id: int, user_id: str,
                         changes: dict[str, bool]) -> dict:
    """Persist an allowlisted update and append a secret-free bounded audit entry."""
    if not isinstance(changes, dict) or not changes:
        raise ConfigurationUpdateError("At least one automod setting is required.")
    lock = getattr(store, "_lock", None)
    if lock is None:
        raise RuntimeError("The configured storage backend does not provide a transaction lock.")

    with lock:
        previous_settings = deepcopy(store.d.get("settings", {}).get(str(guild_id), {}))
        previous_history = deepcopy(store.d.get("dashboard_config_history", []))
        try:
            settings = store.guild(guild_id)
            automod = settings.setdefault("automod", {})
            for feature, enabled in changes.items():
                if feature not in AUTOMOD_FEATURES or type(enabled) is not bool:
                    raise ConfigurationUpdateError("Invalid automod setting.")
                automod[feature] = enabled

            history = store.d.setdefault("dashboard_config_history", [])
            history.append({
                "guild_id": int(guild_id),
                "actor_id": str(user_id),
                "changed_fields": [f"automod.{name}" for name in sorted(changes)],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            del history[:-500]
            store.save()
            return {name: automod[name] for name in changes}
        except Exception:
            if previous_settings:
                store.d.setdefault("settings", {})[str(guild_id)] = previous_settings
            else:
                store.d.setdefault("settings", {}).pop(str(guild_id), None)
            store.d["dashboard_config_history"] = previous_history
            raise


def get_configuration_history(store: object, guild_id: int, *, limit: int = 50) -> list[dict]:
    """Return recent, secret-free dashboard configuration events for one guild."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ConfigurationUpdateError("limit must be between 1 and 100.")
    events = getattr(store, "d", {}).get("dashboard_config_history", [])
    if not isinstance(events, list):
        return []
    return [
        deepcopy(event) for event in reversed(events)
        if isinstance(event, dict) and event.get("guild_id") == int(guild_id)
    ][:limit]
