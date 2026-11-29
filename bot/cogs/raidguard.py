"""Configurable join-burst protection with account-age checks."""
from __future__ import annotations

import logging
import sqlite3
import time
from collections import defaultdict, deque

import discord
from discord.ext import commands

from bot.config import OWNER_IDS, RED
from bot.services.security_audit import record_security_event
from bot.services.security_enforcement import apply_security_action
from bot.services.security_policy import get_security_policy, is_trusted_actor
from bot.utils.checks import staff_only
from bot.utils.helpers import E

log = logging.getLogger(__name__)


class RaidGuard(commands.Cog, name="RaidGuard"):
    def __init__(self, bot):
        self.bot = bot
        self.joins = defaultdict(deque)
        self.until: dict[int, float] = {}

    def _policy(self, guild_id: int) -> dict:
        return get_security_policy(self.bot.settings(guild_id))

    def active(self, guild_id: int) -> bool:
        expires = self.until.get(guild_id, 0)
        if expires <= time.time():
            self.until.pop(guild_id, None)
            return False
        return True

    async def _record(self, guild, action: str, *, target_id=None, outcome: str, details: str = ""):
        store = getattr(self.bot, "store", None)
        if store is None:
            return
        try:
            record_security_event(
                store, guild.id, action, target_id=target_id,
                outcome=outcome, details=details,
            )
        except (OSError, RuntimeError, TypeError, ValueError, sqlite3.Error):
            log.exception("could not persist raid security event for guild %s", guild.id)

    async def screen(self, member: discord.Member):
        """Screen a young account only while raid protection is active."""
        if not self.active(member.guild.id):
            return
        if member.guild.get_member(member.id) is None:
            return
        policy = self._policy(member.guild.id)
        role_ids = [role.id for role in getattr(member, "roles", ())]
        if is_trusted_actor(
            member.id, role_ids, policy, owner_ids=OWNER_IDS,
            guild_owner_id=member.guild.owner_id, bot_id=self.bot.user.id,
        ):
            return
        age_days = (discord.utils.utcnow() - member.created_at).total_seconds() / 86400
        if age_days >= policy["min_account_age_days"]:
            return

        result = await apply_security_action(
            self.bot,
            member.guild,
            member,
            "kick",
            "Raid protection: young account joined during a verified join burst.",
        )
        outcome = "kicked" if not result.startswith("❌") else "kick_failed"
        await self._record(
            member.guild, "raid_member_screened", target_id=member.id,
            outcome=outcome, details=result,
        )

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        guild = member.guild
        settings = self.bot.settings(guild.id)
        if member.bot or not settings["automod"].get("joinraid", True):
            return
        try:
            policy = self._policy(guild.id)
            now, queue = time.time(), self.joins[guild.id]
            queue.append((now, member))
            while queue and now - queue[0][0] > policy["join_window"]:
                queue.popleft()

            if self.active(guild.id):
                await self.screen(member)
            elif len(queue) >= policy["join_threshold"]:
                self.until[guild.id] = now + policy["raid_duration"]
                recent = [joined for _, joined in queue]
                queue.clear()
                await self.bot.log_to(
                    guild, "mod_log",
                    E(
                        "🚨 Raid protection ON",
                        f"{len(recent)} members joined within {policy['join_window']} seconds. "
                        f"For the next {policy['raid_duration'] // 60} minutes, accounts younger "
                        f"than {policy['min_account_age_days']} days are screened.",
                        color=RED,
                    ),
                )
                await self._record(
                    guild, "raid_mode_activated", outcome="activated",
                    details=(
                        f"{len(recent)} joins in {policy['join_window']} seconds; "
                        f"duration={policy['raid_duration']} seconds."
                    ),
                )
                for joined in recent:
                    await self.screen(joined)
        except Exception:
            log.exception("raid guard crashed on a join")

    @commands.command(name="raidmode", description="Show / switch raid protection: !raidmode [on|off]")
    @commands.guild_only()
    @staff_only("automod")
    async def raidmode(self, ctx, state: str = ""):
        state = state.lower()
        policy = self._policy(ctx.guild.id)
        if state == "on":
            self.until[ctx.guild.id] = time.time() + policy["raid_duration"]
        elif state == "off":
            self.until.pop(ctx.guild.id, None)

        left = max(0, int(self.until.get(ctx.guild.id, 0) - time.time()) // 60)
        await ctx.reply(
            f"🚨 Raid protection is **ON** (~{left + 1} min left)."
            if self.active(ctx.guild.id)
            else "✅ Raid protection is off (it switches on by itself during a join flood)."
        )


async def setup(bot):
    await bot.add_cog(RaidGuard(bot))
