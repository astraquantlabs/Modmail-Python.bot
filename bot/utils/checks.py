from __future__ import annotations

from discord.ext import commands

from bot.config import OWNER_IDS


class NotStaff(commands.CheckFailure):
    pass


class NotBotOwner(commands.CheckFailure):
    pass


def staff_only(permission: str | None = None):
    """Require legacy staff access or a configured category-specific role."""
    async def predicate(ctx: commands.Context) -> bool:
        allowed = (ctx.bot.has_staff_permission(ctx.author, permission)
                   if permission else ctx.bot.is_staff(ctx.author))
        if not allowed:
            label = f"{permission.title()} staff only." if permission else "Staff only."
            raise NotStaff(label)
        return True
    return commands.check(predicate)


def owner_only():
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.id not in OWNER_IDS:
            raise NotBotOwner("Owner only.")
        return True
    return commands.check(predicate)
