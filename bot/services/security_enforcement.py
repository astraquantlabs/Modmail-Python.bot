"""Shared entry point for automatic security punishments."""
from __future__ import annotations

from bot.services.moderation import perform

_ALLOWED_ACTIONS = {"warn", "timeout", "kick", "ban", "jail", "quarantine"}


async def apply_security_action(
    bot,
    guild,
    target,
    action: str,
    reason: str,
    duration: int | None = None,
) -> str:
    """Apply a supported automatic action through the existing moderation service.

    The quarantine action maps to the existing jail-role workflow so hierarchy
    checks, case creation and moderation logging remain centralized.
    """
    if action not in _ALLOWED_ACTIONS:
        return f"❌ Unsupported security action: {action}."
    moderation_action = "jail" if action == "quarantine" else action
    return await perform(
        bot,
        guild,
        bot.user,
        target,
        moderation_action,
        reason,
        duration,
        auto=True,
        purge=False,
    )
