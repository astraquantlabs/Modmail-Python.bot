"""Welcome message (inspired by Tortoise's join manager, without its server-specific constants).
Enabled per server once a welcome channel is chosen in $setup."""
from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.config import GREEN, INVITE, PREFIX
from bot.utils.checks import staff_only
from bot.utils.helpers import E, dm

DEFAULT = ("Welcome to **{server}**, {user}! 👋\nPlease read the rules with `/rules` and introduce yourself. "
           "Need staff? Just DM me and I'll open a modmail thread.")


class Welcome(commands.Cog, name="Welcome"):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        s = self.bot.settings(member.guild.id)
        ch = member.guild.get_channel(s["welcome_channel"]) if s["welcome_channel"] else None
        if ch is None:
            return
        text = (s["welcome_text"] or DEFAULT).replace("{user}", member.mention).replace("{server}", member.guild.name)
        try:
            await ch.send(embed=E(None, text, color=GREEN), allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            pass
        await dm(member, embed=E(f"Welcome to {member.guild.name}!",
                                 f"Use `{PREFIX}rules` in the server to read the rules, and DM me any time to reach staff.\n{INVITE or ''}",
                                 color=GREEN))

    @commands.command(description="Set the welcome text ({user} and {server} work). Use 'none' to reset.")
    @commands.guild_only()
    @staff_only()
    async def welcomemsg(self, ctx, *, text: Optional[str] = None):
        s = self.bot.settings(ctx.guild.id)
        if not text or text.lower() == "none":
            s["welcome_text"] = None
            self.bot.store.save()
            return await ctx.reply("✅ Welcome text reset to the default.")
        s["welcome_text"] = text[:1500]
        self.bot.store.save()
        await ctx.reply("✅ Welcome text saved. Pick the welcome channel in `$setup` if you haven't yet.")


async def setup(bot):
    await bot.add_cog(Welcome(bot))
