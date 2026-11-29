"""Pure helpers for identifying security-sensitive Discord configuration changes."""
from __future__ import annotations


DANGEROUS_ROLE_PERMISSIONS = (
    "administrator",
    "manage_guild",
    "manage_roles",
    "manage_channels",
    "ban_members",
    "kick_members",
    "manage_webhooks",
    "manage_messages",
    "manage_events",
    "manage_nicknames",
    "manage_emojis_and_stickers",
    "manage_expressions",
)


def newly_granted_dangerous_permissions(before_role, after_role) -> tuple[str, ...]:
    """Return dangerous permission names newly enabled by a role update."""
    before = before_role.permissions
    after = after_role.permissions
    return tuple(
        name
        for name in DANGEROUS_ROLE_PERMISSIONS
        if not getattr(before, name, False) and getattr(after, name, False)
    )


def is_dangerous_role_update(before_role, after_role) -> bool:
    """Whether an update newly grants at least one powerful role permission."""
    return bool(newly_granted_dangerous_permissions(before_role, after_role))
