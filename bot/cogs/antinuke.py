"""Anti-nuke (from app.py): bans anyone (except the owners) who deletes 3+ channels/roles or bans/kicks 3+ people
within 10 seconds, and kicks unauthorised bots that get added. Needs "View Audit Log" + "Ban Members"."""
from __future__ import annotations

import asyncio
import contextlib
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Optional

import discord
from discord.ext import commands

from bot.config import NUKE_COUNT, NUKE_SECONDS, OWNER_IDS
from bot.services.moderation import add_case


class AntiNuke(commands.Cog, name="AntiNuke"):
    def __init__(self, bot):
        self.bot = bot
        self.log = defaultdict(deque)
        self.seen: deque[int] = deque(maxlen=200)     # audit-log entry ids already counted

    async def guard(self, guild: discord.Guild, action: discord.AuditLogAction, bot_member: Optional[discord.Member] = None):
        if not guild.me.guild_permissions.view_audit_log:
            return
        await asyncio.sleep(1)
        try:
            async for entry in guild.audit_logs(limit=1, action=action):
                if (datetime.now(timezone.utc) - entry.created_at).total_seconds() > 15 or entry.id in self.seen:
                    return
                self.seen.append(entry.id)
                actor = entry.user
                if actor is None or actor.id in OWNER_IDS or actor.id in (self.bot.user.id, guild.owner_id):
                    return
                if action == discord.AuditLogAction.bot_add:
                    if bot_member:
                        with contextlib.suppress(discord.HTTPException):
                            await guild.kick(bot_member, reason="Anti-nuke: unauthorised bot")
                        await self.bot.notify_owner(f"🛡️ Kicked bot **{bot_member}** added by **{actor}** in {guild.name}.")
                    return
                dq, now = self.log[(guild.id, actor.id)], time.time()
                dq.append(now)
                while dq and now - dq[0] > NUKE_SECONDS:
                    dq.popleft()
                if len(dq) >= NUKE_COUNT:
                    dq.clear()
                    with contextlib.suppress(discord.HTTPException):
                        await guild.ban(actor, reason="Anti-nuke: mass destructive actions")
                    add_case(self.bot, guild.id, actor.id, self.bot.user.id, "anti-nuke ban", action.name)
                    await self.bot.notify_owner(f"🛡️ Anti-nuke banned **{actor}** in {guild.name} ({action.name}).")
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            await self.guard(member.guild, discord.AuditLogAction.bot_add, bot_member=member)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        await self.guard(channel.guild, discord.AuditLogAction.channel_delete)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        await self.guard(role.guild, discord.AuditLogAction.role_delete)

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        await self.guard(guild, discord.AuditLogAction.ban)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        await self.guard(member.guild, discord.AuditLogAction.kick)


async def setup(bot):
    await bot.add_cog(AntiNuke(bot))
