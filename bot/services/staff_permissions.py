"""Pure helpers for category-based staff role permissions."""

from __future__ import annotations

STAFF_PERMISSION_CATEGORIES = ("moderation", "modmail", "automod", "community")


def role_has_permission(member_role_ids, allowed_role_ids) -> bool:
    """Return whether a member has at least one explicitly allowed role."""
    allowed = {role_id for role_id in allowed_role_ids if type(role_id) is int}
    return any(type(role_id) is int and role_id in allowed for role_id in member_role_ids)
