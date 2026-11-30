"""Deny-by-default permission templates for guild-scoped dashboard actions.

Global ownership is deliberately evaluated separately from server roles. A guild
role can never grant global Bot Owner privileges.
"""
from __future__ import annotations

from types import MappingProxyType


DEFAULT_ROLE_PERMISSIONS = MappingProxyType(
    {
        "server_administrator": frozenset(
            {
                "overview.read",
                "servers.read",
                "settings.read",
                "settings.write",
                "moderation.read",
                "moderation.write",
                "security.read",
                "security.antinuke.write",
                "tickets.read",
                "tickets.manage",
                "programming.read",
                "programming.manage",
                "staff.read",
                "staff.manage",
                "audit.read",
            }
        ),
        "moderator": frozenset(
            {
                "overview.read",
                "servers.read",
                "moderation.read",
                "moderation.write",
                "tickets.read",
                "tickets.respond",
                "programming.read",
            }
        ),
        "viewer": frozenset(
            {
                "overview.read",
                "servers.read",
                "settings.read",
                "moderation.read",
                "security.read",
                "tickets.read",
                "programming.read",
                "staff.read",
            }
        ),
    }
)


def is_global_owner(authenticated_user_id: str | None, configured_owner_id: int | None) -> bool:
    """Return true only for the exact server-configured Discord owner identity."""
    if configured_owner_id is None or not isinstance(authenticated_user_id, str):
        return False
    if not authenticated_user_id.isdecimal():
        return False
    return int(authenticated_user_id) == configured_owner_id


def role_allows(role: str | None, permission: str) -> bool:
    """Check a default guild role template; unknown roles/permissions are denied."""
    if not isinstance(role, str) or not isinstance(permission, str) or not permission:
        return False
    return permission in DEFAULT_ROLE_PERMISSIONS.get(role, ())
