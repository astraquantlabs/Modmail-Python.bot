"""Join-raid protection: a burst of joins switches raid protection on for a few minutes.
While it is on, brand-new accounts that join are kicked (they can rejoin later). Switch manually with !raidmode."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque

import discord
from discord.ext import commands

from bot.config import JOIN_COUNT, JOIN_SECONDS, RAID_MODE_MINUTES, RED, YOUNG_ACCOUNT_DAYS
from bot.services.moderation import perform
from bot.utils.checks import staff_only
from bot.utils.helpers import E

log = logging.getLogger(__name__)


class RaidGuard(commands.Cog, name="RaidGuard"):
    def __init__(self, bot):
        self.bot = bot
        self.joins = defaultdict(deque)       # guild id -> deque[(time, member)]
        self.until: dict[int, float] = {}

    def active(self, guild_id: int) -> bool:
        return self.until.get(guild_id, 0) > time.time()

    async def screen(self, member: discord.Member):
        if member.guild.get_member(member.id) is None:
            return
        if (discord.utils.utcnow() - member.created_at).days < YOUNG_ACCOUNT_DAYS:
            await perform(self.bot, member.guild, self.bot.user, member, "kick",
                          "Automod: the server is under raid protection - please try joining again later.", auto=True, purge=False)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        g = member.guild
        if member.bot or not self.bot.settings(g.id)["automod"].get("joinraid", True):
            return
        try:
            now, dq = time.time(), self.joins[g.id]
            dq.append((now, member))
            while dq and now - dq[0][0] > JOIN_SECONDS:
                dq.popleft()
            if self.active(g.id):
                await self.screen(member)
            elif len(dq) >= JOIN_COUNT:
                self.until[g.id] = now + RAID_MODE_MINUTES * 60
                recent = [m for _, m in dq]
                dq.clear()
                await self.bot.log_to(g, "mod_log", E("🚨 Raid protection ON",
                                                      f"{len(recent)} members joined within {JOIN_SECONDS}s. For the next {RAID_MODE_MINUTES} minutes "
                                                      f"accounts younger than {YOUNG_ACCOUNT_DAYS} days are kicked on join.", color=RED))
                for m in recent:
                    await self.screen(m)
        except Exception:
            log.exception("raid guard crashed on a join")

    @commands.command(name="raidmode", description="Show / switch raid protection: !raidmode [on|off]")
    @commands.guild_only()
    @staff_only("automod")
    async def raidmode(self, ctx, state: str = ""):
        state = state.lower()
        if state == "on":
            self.until[ctx.guild.id] = time.time() + RAID_MODE_MINUTES * 60
        elif state == "off":
            self.until.pop(ctx.guild.id, None)
        left = max(0, int(self.until.get(ctx.guild.id, 0) - time.time()) // 60)
        await ctx.reply(f"🚨 Raid protection is **ON** (~{left + 1} min left)." if self.active(ctx.guild.id)
                        else "✅ Raid protection is off (it switches on by itself during a join flood).")


async def setup(bot):
    await bot.add_cog(RaidGuard(bot))
