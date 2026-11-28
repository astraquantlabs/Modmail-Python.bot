"""Small background tidy-ups. Nothing is created automatically: roles and channels are only set up by the owner with `$setup`."""
from __future__ import annotations

import contextlib

import discord
from discord.ext import commands

KEYS = ("mod_log", "msg_log", "mm_log", "mm_category")


class Housekeeping(commands.Cog, name="Housekeeping"):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        """Forget deleted log channels so nothing keeps trying to send to them (pick new ones in $setup)."""
        s, changed = self.bot.settings(channel.guild.id), False
        for key in KEYS:
            if s[key] == channel.id:
                s[key], changed = None, True
        if changed:
            self.bot.store.save()

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel):
        """New channels are hidden from the Jailed role automatically."""
        role = discord.utils.get(channel.guild.roles, name="Jailed")
        if role and channel.name != "jail":
            with contextlib.suppress(discord.HTTPException):
                await channel.set_permissions(role, view_channel=False, send_messages=False, connect=False)


async def setup(bot):
    await bot.add_cog(Housekeeping(bot))
