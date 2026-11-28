from __future__ import annotations

import contextlib
import time

import discord
from discord.ext import commands, tasks

from bot.utils.helpers import E, dm, parse_duration


class Reminders(commands.Cog, name="Reminders"):
    def __init__(self, bot):
        self.bot = bot
        self.loop.start()

    def cog_unload(self):
        self.loop.cancel()

    @commands.hybrid_command(description="Set a reminder, e.g. remind 10m take a break")
    async def remind(self, ctx, duration: str, *, content: str):
        secs = parse_duration(duration)
        if not secs or secs > 365 * 86400:
            return await ctx.reply("Use a duration like `10m`, `2h30m`, `1d` (max 1 year).", ephemeral=True)
        rem = self.bot.store.d["reminders"]
        if sum(1 for r in rem if r["user"] == ctx.author.id) >= 25:
            return await ctx.reply("You already have 25 reminders.", ephemeral=True)
        at = time.time() + secs
        rem.append({"user": ctx.author.id, "channel": ctx.channel.id, "at": at, "text": content[:500]})
        self.bot.store.save()
        await ctx.reply(f"⏰ Okay, I'll remind you <t:{int(at)}:R>.")

    @commands.hybrid_command(description="List your pending reminders")
    async def reminders(self, ctx):
        mine = sorted((r for r in self.bot.store.d["reminders"] if r["user"] == ctx.author.id), key=lambda r: r["at"])
        if not mine:
            return await ctx.reply("You have no reminders.", ephemeral=True)
        await ctx.reply(embed=E("Your reminders", "\n".join(f"**{i}.** <t:{int(r['at'])}:R> - {r['text'][:80]}"
                                                           for i, r in enumerate(mine, 1))), ephemeral=True)

    @commands.hybrid_command(description="Cancel a reminder by its number from /reminders")
    async def unremind(self, ctx, number: int):
        mine = sorted((r for r in self.bot.store.d["reminders"] if r["user"] == ctx.author.id), key=lambda r: r["at"])
        if not 1 <= number <= len(mine):
            return await ctx.reply("No reminder with that number.", ephemeral=True)
        self.bot.store.d["reminders"].remove(mine[number - 1])
        self.bot.store.save()
        await ctx.reply("🗑️ Reminder cancelled.")

    @tasks.loop(seconds=15)
    async def loop(self):
        now = time.time()
        due = [r for r in self.bot.store.d["reminders"] if r["at"] <= now]
        for r in due:
            self.bot.store.d["reminders"].remove(r)
            text = f"<@{r['user']}> ⏰ Reminder: {r['text']}"
            ch, sent = self.bot.get_channel(r["channel"]), False
            if ch:
                with contextlib.suppress(discord.HTTPException):
                    await ch.send(text, allowed_mentions=discord.AllowedMentions(users=True))
                    sent = True
            if not sent:
                u = self.bot.get_user(r["user"])
                if u:
                    await dm(u, text)
        if due:
            self.bot.store.save()

    @loop.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Reminders(bot))
