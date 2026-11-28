from __future__ import annotations

from typing import Optional

import discord
from discord.ext import commands

from bot.config import PREFIX
from bot.utils.helpers import E


class Subscribe(commands.Cog, name="Subscribe"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Toggle an announcement role (no role = list them)")
    @commands.guild_only()
    async def subscribe(self, ctx, role: Optional[discord.Role] = None):
        ids = self.bot.settings(ctx.guild.id)["subs"]
        if role is None:
            if not ids:
                return await ctx.reply("No subscribable roles yet. An admin can add them with `$setup`.", ephemeral=True)
            lines = [f"<@&{i}> - {'✅ subscribed' if any(r.id == i for r in ctx.author.roles) else 'not subscribed'}" for i in ids]
            return await ctx.reply(embed=E("Subscribable roles", "\n".join(lines) + f"\n\nUse `{PREFIX}subscribe @role` to toggle."))
        if role.id not in ids:
            return await ctx.reply("That role is not subscribable.", ephemeral=True)
        try:
            if role in ctx.author.roles:
                await ctx.author.remove_roles(role, reason="unsubscribe")
                await ctx.reply(f"Unsubscribed from **{role.name}**.")
            else:
                await ctx.author.add_roles(role, reason="subscribe")
                await ctx.reply(f"Subscribed to **{role.name}**.")
        except discord.Forbidden:
            await ctx.reply("I can't manage that role (it is above my top role).", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Subscribe(bot))
