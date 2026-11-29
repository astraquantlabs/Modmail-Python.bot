"""Persistent, bounded security-event history shared by security cogs and commands."""
from __future__ import annotations

import copy
import time
from typing import Any

MAX_SECURITY_EVENTS = 5000
MAX_GUILD_SECURITY_EVENTS = 1000


def record_security_event(
    store,
    guild_id: int,
    action: str,
    *,
    actor_id: int | None = None,
    target_id: int | None = None,
    outcome: str,
    details: str = "",
    timestamp: int | None = None,
) -> dict[str, Any]:
    """Append one event, retaining 1,000 per guild and 5,000 globally."""
    event = {
        "guild": guild_id,
        "actor": actor_id,
        "action": action,
        "target": target_id,
        "outcome": outcome,
        "details": (details or "")[:500],
        "at": int(time.time()) if timestamp is None else timestamp,
    }
    events = store.d.setdefault("security_events", [])
    events.append(event)
    guild_indexes = [
        index for index, existing in enumerate(events)
        if isinstance(existing, dict) and existing.get("guild") == guild_id
    ]
    excess = len(guild_indexes) - MAX_GUILD_SECURITY_EVENTS
    if excess > 0:
        remove = set(guild_indexes[:excess])
        events[:] = [item for index, item in enumerate(events) if index not in remove]
    del events[:-MAX_SECURITY_EVENTS]
    store.save()
    return copy.deepcopy(event)


def recent_security_events(store, guild_id: int, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return newest-first event copies for a guild."""
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer between 1 and 50")
    events = store.d.get("security_events", [])
    matching = [event for event in events if isinstance(event, dict) and event.get("guild") == guild_id]
    return copy.deepcopy(list(reversed(matching[-limit:])))
