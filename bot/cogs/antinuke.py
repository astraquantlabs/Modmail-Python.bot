"""Anti-nuke protection based on correlated Discord audit-log events.

Requires the bot to have View Audit Log and the appropriate moderation
permissions. Audit entries are matched to the event target before they can
contribute to an enforcement threshold.
"""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from datetime import timezone
from typing import Optional

import discord
from discord.ext import commands

from bot.config import NUKE_COUNT, NUKE_SECONDS, OWNER_IDS
from bot.services.moderation import add_case


class AntiNuke(commands.Cog, name="AntiNuke"):
    def __init__(self, bot):
        self.bot = bot
        self.log = defaultdict(deque)
        self.seen: deque[int] = deque(maxlen=500)
        self._audit_lock = asyncio.Lock()
        self._enforcing: set[tuple[int, int]] = set()

    async def _matching_entry(self, guild: discord.Guild, action: discord.AuditLogAction,
                              target_id: int) -> Optional[discord.AuditLogEntry]:
        """Find a recent audit entry for this exact event target.

        Discord audit-log updates can lag behind gateway events. Retry briefly,
        but never attribute an unrelated latest entry to this event.
        """
        for attempt in range(4):
            try:
                async for entry in guild.audit_logs(limit=10, action=action):
                    created_at = entry.created_at
                    if created_at.tzinfo is None:
                        created_at = created_at.replace(tzinfo=timezone.utc)
                    age = (discord.utils.utcnow() - created_at).total_seconds()
                    if age < -5 or age > 20:
                        continue
                    target = entry.target
                    if getattr(target, "id", None) != target_id:
                        continue
                    return entry
            except discord.HTTPException:
                return None
            if attempt < 3:
                await asyncio.sleep(0.35 * (attempt + 1))
        return None

    async def guard(self, guild: discord.Guild, action: discord.AuditLogAction,
                    target_id: int, bot_member: Optional[discord.Member] = None):
        me = guild.me
        if me is None or not me.guild_permissions.view_audit_log:
            return

        # Audit-log I/O and retry sleeps must not hold a process-wide lock.
        # Only the in-memory duplicate/threshold bookkeeping is protected.
        entry = await self._matching_entry(guild, action, target_id)
        if entry is None:
            return
        async with self._audit_lock:
            if entry.id in self.seen:
                return
            self.seen.append(entry.id)

        actor = entry.user
        if actor is None or actor.id in OWNER_IDS or actor.id in (self.bot.user.id, guild.owner_id):
            return

        if action == discord.AuditLogAction.bot_add:
            if bot_member is None or bot_member.id != target_id:
                return

            # A bot added by a server manager is not an unauthorised addition.
            # Resolve the inviter before taking action; if their permissions
            # cannot be verified, fail safely and alert the configured owner.
            try:
                actor_member = guild.get_member(actor.id) or await guild.fetch_member(actor.id)
            except discord.HTTPException:
                await self.bot.notify_owner(
                    f"⚠️ A bot (**{bot_member}**) was added to {guild.name}, but I could not "
                    f"verify inviter **{actor}**. No automatic removal was attempted."
                )
                return

            permissions = actor_member.guild_permissions
            if permissions.administrator or permissions.manage_guild:
                await self.bot.notify_owner(
                    f"ℹ️ Bot **{bot_member}** was added to {guild.name} by authorised server "
                    f"manager **{actor}**. No action was taken."
                )
                return

            try:
                await guild.kick(bot_member, reason="Anti-nuke: bot added by a non-manager")
            except discord.HTTPException:
                await self.bot.notify_owner(
                    f"🛡️ Could not remove bot **{bot_member}** added by **{actor}** in {guild.name}."
                )
                return
            await self.bot.notify_owner(
                f"🛡️ Kicked bot **{bot_member}** added by **{actor}** without Manage Server "
                f"or Administrator in {guild.name}."
            )
            return

        key = (guild.id, actor.id)
        async with self._audit_lock:
            dq = self.log[key]
            now = time.monotonic()
            dq.append(now)
            while dq and now - dq[0] > NUKE_SECONDS:
                dq.popleft()
            if len(dq) < NUKE_COUNT or key in self._enforcing:
                return
            self._enforcing.add(key)

        try:
            actor_member = guild.get_member(actor.id)
            if actor_member is not None and actor_member.top_role >= me.top_role:
                await self.bot.notify_owner(
                    f"⚠️ Anti-nuke threshold reached for **{actor}** in {guild.name}, "
                    "but the bot cannot ban this role position."
                )
                return
            try:
                await guild.ban(actor, reason="Anti-nuke: mass destructive actions")
            except discord.HTTPException:
                await self.bot.notify_owner(
                    f"⚠️ Anti-nuke threshold reached for **{actor}** in {guild.name}, "
                    "but Discord rejected the ban."
                )
                return

            try:
                add_case(self.bot, guild.id, actor.id, self.bot.user.id, "anti-nuke ban", action.name)
            except (OSError, RuntimeError, TypeError):
                await self.bot.notify_owner(
                    f"🛡️ Anti-nuke banned **{actor}** in {guild.name} ({action.name}), "
                    "but the moderation case could not be saved. Check the bot data file."
                )
            else:
                await self.bot.notify_owner(
                    f"🛡️ Anti-nuke banned **{actor}** in {guild.name} ({action.name})."
                )
        finally:
            async with self._audit_lock:
                dq.clear()
                self._enforcing.discard(key)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            await self.guard(member.guild, discord.AuditLogAction.bot_add,
                             target_id=member.id, bot_member=member)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        await self.guard(channel.guild, discord.AuditLogAction.channel_delete, target_id=channel.id)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        await self.guard(role.guild, discord.AuditLogAction.role_delete, target_id=role.id)

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        await self.guard(guild, discord.AuditLogAction.ban, target_id=user.id)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        await self.guard(member.guild, discord.AuditLogAction.kick, target_id=member.id)


async def setup(bot):
    await bot.add_cog(AntiNuke(bot))
