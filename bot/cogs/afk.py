"""AFK status (from Tortoise, rebuilt on the JSON store instead of PostgreSQL)."""
from __future__ import annotations

import time
from typing import Optional

import discord
from discord.ext import commands, tasks

from bot.utils.helpers import E, human, parse_duration


class AFK(commands.Cog, name="AFK"):
    def __init__(self, bot):
        self.bot = bot
        self._notified: dict[tuple[int, int], float] = {}
        self.cleanup.start()

    def cog_unload(self):
        self.cleanup.cancel()

    @property
    def data(self) -> dict:
        return self.bot.store.d["afk"]

    @commands.hybrid_command(description="Set yourself AFK. Optional duration like 2h or 1d, then a reason.")
    @commands.guild_only()
    async def afk(self, ctx, duration: Optional[str] = None, *, reason: Optional[str] = None):
        secs = parse_duration(duration) if duration else None
        if duration and not secs:   # "!afk lunch time" -> everything is the reason
            reason, duration = f"{duration} {reason or ''}".strip(), None
        now = time.time()
        self.data[f"{ctx.guild.id}:{ctx.author.id}"] = {
            "until": now + secs if secs else None, "reason": (reason or "")[:200], "since": now}
        self.bot.store.save()
        e = E(None, f"💤 You are now AFK{f' for {human(secs)}' if secs else ''}. Send any message to come back.")
        if reason:
            e.add_field(name="Reason", value=reason[:200])
        await ctx.reply(embed=e)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        gid, now = message.guild.id, time.time()
        key = f"{gid}:{message.author.id}"
        entry = self.data.get(key)
        if entry and now - entry["since"] > 3:      # small grace so the /afk command itself doesn't cancel it
            del self.data[key]
            self.bot.store.save()
            try:
                await message.channel.send(f"👋 Welcome back {message.author.mention}, I removed your AFK.", delete_after=8,
                                           allowed_mentions=discord.AllowedMentions(users=True))
            except discord.HTTPException:
                pass

        targets = set(message.mentions)
        ref = message.reference.resolved if message.reference else None
        if isinstance(ref, discord.Message):
            targets.add(ref.author)
        for member in targets:
            if member.bot or member.id == message.author.id:
                continue
            tkey = f"{gid}:{member.id}"
            data = self.data.get(tkey)
            if not data:
                continue
            if data["until"] and data["until"] <= now:
                del self.data[tkey]
                continue
            if now - self._notified.get((message.channel.id, member.id), 0) < 30:
                continue
            self._notified[(message.channel.id, member.id)] = now
            left = f" for another {human(int(data['until'] - now))}" if data["until"] else ""
            text = f"💤 **{member.display_name}** is AFK{left}" + (f": {data['reason']}" if data["reason"] else ".")
            try:
                await message.channel.send(text, delete_after=15)
            except discord.HTTPException:
                pass

    @tasks.loop(minutes=5)
    async def cleanup(self):
        now = time.time()
        gone = [k for k, v in self.data.items() if v["until"] and v["until"] <= now]
        for k in gone:
            del self.data[k]
        if gone:
            self.bot.store.save()

    @cleanup.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(AFK(bot))
