from __future__ import annotations

from discord.ext import commands

from bot.config import OWNER_IDS


class NotStaff(commands.CheckFailure):
    pass


class NotBotOwner(commands.CheckFailure):
    pass


def staff_only():
    """Command check: server staff (staff role, admins, server owner, bot owner)."""
    async def predicate(ctx: commands.Context) -> bool:
        if not ctx.bot.is_staff(ctx.author):
            raise NotStaff("Staff only.")
        return True
    return commands.check(predicate)


def owner_only():
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.id not in OWNER_IDS:
            raise NotBotOwner("Owner only.")
        return True
    return commands.check(predicate)
