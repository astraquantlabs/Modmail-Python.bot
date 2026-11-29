"""Staff-facing moderation analytics commands."""
from __future__ import annotations

import time

import discord
from discord.ext import commands

from bot.services.moderation_analytics import summarize_cases
from bot.utils.checks import staff_only
from bot.utils.helpers import E


class ModerationIntelligence(commands.Cog, name="ModerationIntelligence"):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="modstats", description="Show moderation analytics for the last N days")
    @commands.guild_only()
    @staff_only("moderation")
    async def modstats(self, ctx, days: int = 7):
        if not 1 <= days <= 90:
            return await ctx.reply("Choose a reporting window from 1 to 90 days.")
        summary = summarize_cases(
            self.bot.store.d["cases"],
            guild_id=ctx.guild.id,
            since=int(time.time()) - days * 86400,
        )
        actions = summary["actions"]
        action_text = "\n".join(f"**{name.title()}** — {count}" for name, count in actions.items()) or "No recorded actions."
        moderators = "\n".join(
            f"<@{user_id}> — {count}" for user_id, count in summary["top_moderators"]
        ) or "No recorded moderator activity."
        embed = E(f"Moderation analytics · {days} days", color=discord.Colour.orange().value)
        embed.add_field(name="Total cases", value=str(summary["total"]))
        embed.add_field(name="Unique users actioned", value=str(summary["unique_targets"]))
        embed.add_field(name="Automated cases", value=str(summary["automated"]))
        embed.add_field(name="Actions", value=action_text[:1000], inline=False)
        embed.add_field(name="Most active moderators", value=moderators[:1000], inline=False)
        embed.set_footer(text="Based on the existing moderation case ledger; this is not a message-volume metric.")
        await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(ModerationIntelligence(bot))
