"""Message & member logs (from Tortoise's security cog). Posts to the 'message log' channel set in $setup."""
from __future__ import annotations

import io

import discord
from discord.ext import commands

from bot.config import GREEN, ORANGE, RED
from bot.utils.helpers import E


def describe(message: discord.Message) -> str:
    parts = [message.content.strip()] if message.content else []
    parts += [f"[Attachment] {a.url}" for a in message.attachments]
    parts += [f"[Embed] {(e.title or e.description or e.url or '')[:100]}" for e in message.embeds]
    if message.stickers:
        parts.append("[Sticker]")
    return "\n".join(parts) or "[no content]"


class MessageLog(commands.Cog, name="Logging"):
    def __init__(self, bot):
        self.bot = bot

    def skip(self, message: discord.Message) -> bool:
        if message.guild is None or message.author.bot:
            return True
        return message.channel.id == self.bot.settings(message.guild.id)["msg_log"]

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if self.skip(message):
            return
        if message.id in self.bot.suppressed_deletes:      # automod already logged this one
            self.bot.suppressed_deletes.discard(message.id)
            return
        e = E("🗑️ Message deleted", describe(message)[:3900], color=RED)
        e.add_field(name="Channel", value=message.channel.mention)
        e.set_footer(text=f"{message.author} • {message.author.id}", icon_url=message.author.display_avatar.url)
        await self.bot.log_to(message.guild, "msg_log", e)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if self.skip(after) or before.content == after.content:
            return
        e = E("✏️ Message edited", color=ORANGE)
        e.add_field(name="Before", value=(before.content or "-")[:1000], inline=False)
        e.add_field(name="After", value=(after.content or "-")[:1000], inline=False)
        e.add_field(name="Channel", value=f"{after.channel.mention} • [jump]({after.jump_url})")
        e.set_footer(text=f"{after.author} • {after.author.id}", icon_url=after.author.display_avatar.url)
        await self.bot.log_to(after.guild, "msg_log", e)

    @commands.Cog.listener()
    async def on_bulk_message_delete(self, messages: list[discord.Message]):
        messages = [m for m in messages if not self.skip(m)]
        if not messages:
            return
        guild = messages[0].guild
        lines = [f"[{m.created_at:%Y-%m-%d %H:%M}] #{m.channel} {m.author} ({m.author.id}): {describe(m)}" for m in messages]
        await self.bot.log_to(guild, "msg_log", E("🧹 Bulk delete", f"{len(messages)} messages removed.", color=RED),
                              file=discord.File(io.BytesIO("\n".join(lines).encode("utf-8")), filename="bulk-delete.txt"))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        age = (discord.utils.utcnow() - member.created_at).days
        e = E("📥 Member joined", f"{member.mention} (`{member.id}`)\nAccount created {discord.utils.format_dt(member.created_at, 'R')}",
              color=GREEN)
        if age < 7:
            e.add_field(name="⚠️ New account", value=f"Only {age} day(s) old.")
        e.set_thumbnail(url=member.display_avatar.url)
        await self.bot.log_to(member.guild, "msg_log", e)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        roles = ", ".join(r.name for r in member.roles if not r.is_default())[:900] or "none"
        e = E("📤 Member left", f"{member} (`{member.id}`)", color=ORANGE)
        e.add_field(name="Roles", value=roles)
        await self.bot.log_to(member.guild, "msg_log", e)


async def setup(bot):
    await bot.add_cog(MessageLog(bot))
