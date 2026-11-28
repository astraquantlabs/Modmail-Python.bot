"""Pure validation helpers for member self-assignable roles."""
from __future__ import annotations


def normalize_role_ids(role_ids) -> list[int]:
    """Return unique positive role IDs, preserving order and ignoring bad data."""
    normalized = []
    seen = set()
    for value in role_ids if isinstance(role_ids, (list, tuple, set)) else ():
        try:
            role_id = int(value)
        except (TypeError, ValueError):
            continue
        if role_id > 0 and role_id not in seen:
            normalized.append(role_id)
            seen.add(role_id)
    return normalized


def is_assignable_role(role_id: int, *, everyone_id: int, managed: bool,
                       role_position: int, bot_top_role_position: int) -> bool:
    """Check the platform-independent constraints for granting a role."""
    return (role_id != everyone_id and not managed
            and role_position < bot_top_role_position)
