"""Giveaways with a persistent Join button (Tortoise's giveaway idea, no database or questionnaire)."""
from __future__ import annotations

import contextlib
import random
import time

import discord
from discord.ext import commands, tasks

from bot.utils.checks import staff_only
from bot.utils.helpers import E, parse_duration


class JoinView(discord.ui.View):
    def __init__(self, cog: "Giveaway"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Join / leave", emoji="🎉", style=discord.ButtonStyle.success, custom_id="pyds:giveaway:join")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        gw = self.cog.data.get(str(interaction.message.id))
        if not gw or gw["ended"]:
            return await interaction.response.send_message("This giveaway has ended.", ephemeral=True)
        uid = interaction.user.id
        if uid in gw["entries"]:
            gw["entries"].remove(uid)
            text = "You left the giveaway."
        else:
            gw["entries"].append(uid)
            text = "You're in! Good luck 🍀"
        self.cog.bot.store.save()
        await interaction.response.send_message(f"{text} ({len(gw['entries'])} entries)", ephemeral=True)


class Giveaway(commands.Cog, name="Giveaway"):
    def __init__(self, bot):
        self.bot = bot

    @property
    def data(self) -> dict:
        return self.bot.store.d["giveaways"]

    async def cog_load(self):
        self.bot.add_view(JoinView(self))       # keeps buttons working after a restart
        self.loop.start()

    def cog_unload(self):
        self.loop.cancel()

    async def finish(self, message_id: str, reroll: bool = False) -> str:
        gw = self.data.get(message_id)
        if not gw:
            return "❌ No giveaway with that message ID."
        guild = self.bot.get_guild(gw["guild"])
        ch = self.bot.get_channel(gw["channel"])
        if not guild or not ch:
            return "❌ I can't reach that giveaway's channel."
        pool = [u for u in gw["entries"] if guild.get_member(u)]
        winners = random.sample(pool, min(gw["winners"], len(pool))) if pool else []
        gw["ended"] = True
        self.bot.store.save()
        mentions = ", ".join(f"<@{w}>" for w in winners) or "nobody (no valid entries)"
        with contextlib.suppress(discord.HTTPException):
            msg = await ch.fetch_message(int(message_id))
            await msg.edit(embed=E(f"🎉 {gw['prize']} - ended", f"Winners: {mentions}\nEntries: {len(gw['entries'])}", color=0x95A5A6), view=None)
            await msg.reply(f"{'🔁 Rerolled! ' if reroll else ''}Congratulations {mentions}! You won **{gw['prize']}**.",
                            allowed_mentions=discord.AllowedMentions(users=True))
        return f"✅ Winners: {mentions}"

    @tasks.loop(seconds=15)
    async def loop(self):
        now = time.time()
        for mid, gw in list(self.data.items()):
            if not gw["ended"] and gw["ends"] <= now:
                await self.finish(mid)

    @loop.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()

    @commands.group(name="giveaway", invoke_without_command=True, description="List active giveaways")
    @commands.guild_only()
    @staff_only("community")
    async def giveaway(self, ctx):
        act = [(m, g) for m, g in self.data.items() if g["guild"] == ctx.guild.id and not g["ended"]]
        if not act:
            return await ctx.reply("No active giveaways.", ephemeral=True)
        await ctx.reply(embed=E("Active giveaways", "\n".join(f"`{m}` **{g['prize']}** - ends <t:{int(g['ends'])}:R> ({len(g['entries'])} entries)"
                                                          for m, g in act)), ephemeral=True)

    @giveaway.command(name="start", description="Start a giveaway, e.g. start 1h 1 Nitro")
    @commands.guild_only()
    @staff_only("community")
    async def start(self, ctx, duration: str, winners: commands.Range[int, 1, 20], *, prize: str):
        secs = parse_duration(duration)
        if not secs or not 10 <= secs <= 30 * 86400:
            return await ctx.reply("Use a duration between `10s` and `30d`, e.g. `2h`.", ephemeral=True)
        ends = time.time() + secs
        e = E(f"🎉 {prize[:200]}", f"Click the button to enter!\nEnds <t:{int(ends)}:R>\nWinners: **{winners}**\nHosted by {ctx.author.mention}")
        msg = await ctx.channel.send(embed=e, view=JoinView(self))
        self.data[str(msg.id)] = {"guild": ctx.guild.id, "channel": ctx.channel.id, "prize": prize[:200], "winners": winners,
                                  "ends": ends, "host": ctx.author.id, "entries": [], "ended": False}
        self.bot.store.save()
        await ctx.reply("✅ Giveaway started.", ephemeral=True)

    @giveaway.command(name="end", description="End a giveaway now (give the giveaway message ID)")
    @commands.guild_only()
    @staff_only("community")
    async def end(self, ctx, message_id: str):
        gw = self.data.get(message_id)
        if not gw or gw["guild"] != ctx.guild.id or gw["ended"]:
            return await ctx.reply("No active giveaway with that message ID.", ephemeral=True)
        await ctx.reply(await self.finish(message_id))

    @giveaway.command(name="reroll", description="Pick new winners for an ended giveaway")
    @commands.guild_only()
    @staff_only("community")
    async def reroll(self, ctx, message_id: str):
        gw = self.data.get(message_id)
        if not gw or gw["guild"] != ctx.guild.id or not gw["ended"]:
            return await ctx.reply("No ended giveaway with that message ID.", ephemeral=True)
        await ctx.reply(await self.finish(message_id, reroll=True))


async def setup(bot):
    await bot.add_cog(Giveaway(bot))
