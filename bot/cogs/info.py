"""Information commands (merged from app.py + Tortoise's misc cog)."""
from __future__ import annotations

import os
import platform
import time
from typing import Optional

import discord
from discord.ext import commands

from bot.config import INVITE, RULES
from bot.utils.helpers import E, human

try:
    import psutil
except ImportError:  # optional
    psutil = None


class Information(commands.Cog, name="Information"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Bot latency")
    async def ping(self, ctx):
        await ctx.reply(f"🏓 Pong! `{round(self.bot.latency * 1000)} ms`")

    @commands.hybrid_command(description="Bot statistics: uptime, latency, memory")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def stats(self, ctx):
        b = self.bot
        e = E("Bot stats")
        e.add_field(name="Uptime", value=human(int(time.time() - b.started_at)))
        e.add_field(name="Latency", value=f"{round(b.latency * 1000)} ms")
        e.add_field(name="Servers / Users", value=f"{len(b.guilds)} / {sum(g.member_count or 0 for g in b.guilds)}")
        e.add_field(name="Commands", value=str(len({c.qualified_name for c in b.walk_commands()})))
        e.add_field(name="Cogs", value=str(len(b.cogs)))
        e.add_field(name="Versions", value=f"Python {platform.python_version()} • discord.py {discord.__version__}")
        if psutil:
            p = psutil.Process(os.getpid())
            e.add_field(name="Bot memory", value=f"{p.memory_info().rss / 1024 ** 2:.1f} MB")
            e.add_field(name="Server CPU / RAM", value=f"{psutil.cpu_percent()}% / {psutil.virtual_memory().percent}%")
        await ctx.reply(embed=e)

    @commands.hybrid_command(description="Link to this bot's source code and website")
    async def source(self, ctx):
        await ctx.reply(embed=E(
            "Source Code",
            "**Modmail Python — Python D.S**\n"
            "GitHub: https://github.com/astraquantlabs/Modmail-Python.bot\n"
            "Website: https://python.discordserver.workers.dev/\n\n"
            "Upstream projects: Python Discord's bot and Tortoise Community's bot."
        ))

    @commands.hybrid_command(description="Official Python D.S project branding and links")
    async def branding(self, ctx):
        await ctx.reply(embed=E(
            "Python D.S — Branding",
            "Website: https://python.discordserver.workers.dev/\n"
            "GitHub: https://github.com/astraquantlabs/Modmail-Python.bot"
        ))

    @commands.hybrid_command(description="Get the server invite link")
    async def invite(self, ctx):
        await ctx.reply(embed=E("Invite", INVITE or "No invite link is configured (set INVITE in .env)."))

    @commands.hybrid_command(description="Show the server rules")
    async def rules(self, ctx, number: Optional[int] = None):
        if number:
            if 1 <= number <= len(RULES):
                title, text = RULES[number - 1]
                return await ctx.reply(embed=E(f"Rule {number}: {title}", text))
            return await ctx.reply(f"Pick a rule between 1 and {len(RULES)}.", ephemeral=True)
        await ctx.reply(embed=E("Rules", "\n".join(f"**{i}. {t}**\n{d}" for i, (t, d) in enumerate(RULES, 1))))

    @commands.hybrid_command(description="Server information")
    @commands.guild_only()
    async def server(self, ctx):
        g = ctx.guild
        humans = sum(1 for m in g.members if not m.bot)
        e = E(g.name, g.description or "")
        if g.icon:
            e.set_thumbnail(url=g.icon.url)
        e.add_field(name="Owner", value=f"<@{g.owner_id}>")
        e.add_field(name="Created", value=discord.utils.format_dt(g.created_at, "R"))
        e.add_field(name="Members", value=f"{g.member_count} ({humans} humans)")
        e.add_field(name="Channels", value=f"{len(g.text_channels)} text / {len(g.voice_channels)} voice")
        e.add_field(name="Roles", value=str(len(g.roles)))
        e.add_field(name="Boosts", value=str(g.premium_subscription_count))
        e.set_footer(text=f"ID: {g.id}")
        await ctx.reply(embed=e)

    @commands.hybrid_command(description="Member count")
    @commands.guild_only()
    async def members(self, ctx):
        await ctx.reply(embed=E(None, f"**Member count:** {ctx.guild.member_count}"))

    @commands.hybrid_command(name="user", description="User information")
    async def user_cmd(self, ctx, member: Optional[discord.User] = None):
        u = member or ctx.author
        e = E(str(u))
        e.set_thumbnail(url=u.display_avatar.url)
        e.add_field(name="ID", value=str(u.id))
        e.add_field(name="Created", value=discord.utils.format_dt(u.created_at, "R"))
        e.add_field(name="Bot", value="Yes" if u.bot else "No")
        m = ctx.guild.get_member(u.id) if ctx.guild else None
        if m:
            if m.joined_at:
                e.add_field(name="Joined", value=discord.utils.format_dt(m.joined_at, "R"))
            roles = [r.mention for r in reversed(m.roles) if not r.is_default()]
            e.add_field(name=f"Roles ({len(roles)})", value=" ".join(roles[:15]) or "None", inline=False)
            if self.bot.is_staff(ctx.author):
                from bot.services.moderation import user_cases
                e.add_field(name="Cases (staff only)", value=str(len(user_cases(self.bot, ctx.guild.id, u.id))))
        await ctx.reply(embed=e)

    @commands.hybrid_command(description="Show the raw content of a message (reply to it or give its ID)")
    async def raw(self, ctx, message_id: Optional[str] = None):
        target = None
        try:
            if message_id:
                target = await ctx.channel.fetch_message(int(message_id))
            elif ctx.message.reference and ctx.message.reference.message_id:
                target = await ctx.channel.fetch_message(ctx.message.reference.message_id)
        except (ValueError, discord.HTTPException):
            pass
        if not target:
            return await ctx.reply("Give a message ID or reply to a message.", ephemeral=True)
        text = (target.content or "(no text content)").replace("```", "`\u200b``")
        await ctx.reply(f"```\n{text[:1900]}\n```")


async def setup(bot):
    await bot.add_cog(Information(bot))
