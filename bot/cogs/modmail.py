"""Modmail: members DM the bot -> a private staff channel opens.

  plain messages in a thread  = internal staff notes (NOT sent to the user)
  !reply / !r <text>          = reply to the user         !areply <text> = anonymous reply
  !close [reason]             = close thread + save transcript to the modmail log channel
Setup (owner): $setup
"""
from __future__ import annotations

import asyncio
import contextlib
import io
import logging
import re
from typing import Optional

import discord
from discord.ext import commands

from bot.config import BLUE, GREEN, PREFIX, RED
from bot.services.moderation import user_cases
from bot.utils.checks import staff_only
from bot.utils.helpers import E

log = logging.getLogger(__name__)


def _save_store(bot) -> bool:
    """Persist Modmail state without turning a storage outage into lost delivery."""
    try:
        bot.store.save()
    except (OSError, RuntimeError, TypeError):
        setattr(bot, "_modmail_pending_store_save", True)
        log.exception("could not persist Modmail state; it will be retried")
        return False
    setattr(bot, "_modmail_pending_store_save", False)
    return True


def thread_user(channel, bot=None, *, persist: bool = True) -> Optional[int]:
    """Resolve a thread from persistent channel metadata.

    The topic fallback supports threads created by older bot versions. New
    threads are mapped by channel ID, so editing a channel topic cannot retarget
    an existing support conversation.
    """
    if bot is not None and channel.guild is not None:
        mapping = bot.settings(channel.guild.id).setdefault("mm_threads", {})
        stored = mapping.get(str(channel.id))
        if stored is not None:
            try:
                return int(stored)
            except (TypeError, ValueError):
                return None
    m = re.match(r"modmail:(\d+)", getattr(channel, "topic", None) or "")
    if not m:
        return None
    user_id = int(m.group(1))
    if bot is not None and channel.guild is not None:
        bot.settings(channel.guild.id).setdefault("mm_threads", {})[str(channel.id)] = user_id
        if persist:
            _save_store(bot)
    return user_id


class Modmail(commands.Cog, name="Modmail"):
    def __init__(self, bot):
        self.bot = bot

    # ---- lookups ---------------------------------------------------------------------------
    def category(self, guild) -> Optional[discord.CategoryChannel]:
        cid = self.bot.settings(guild.id)["mm_category"]
        cat = guild.get_channel(cid) if cid else None
        return cat if isinstance(cat, discord.CategoryChannel) else None

    def find_thread(self, guild, user_id: int) -> Optional[discord.TextChannel]:
        cat = self.category(guild)
        found = None
        migrated = False
        if cat:
            mapping = self.bot.settings(guild.id).setdefault("mm_threads", {})
            for ch in cat.text_channels:
                key = str(ch.id)
                had_mapping = key in mapping
                owner_id = thread_user(ch, self.bot, persist=False)
                if not had_mapping and owner_id is not None:
                    migrated = True
                if owner_id == user_id:
                    found = ch
        if migrated:
            setattr(self.bot, "_modmail_pending_store_save", True)
        if migrated or getattr(self.bot, "_modmail_pending_store_save", False):
            _save_store(self.bot)
        return found

    def find_guild(self, user_id: int) -> Optional[discord.Guild]:
        for g in self.bot.guilds:
            if self.category(g) and g.get_member(user_id):
                return g
        return None

    async def create_thread(self, guild: discord.Guild, user: discord.abc.User, opened_by=None) -> discord.TextChannel:
        s = self.bot.settings(guild.id)
        ow = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True,
                                                  read_message_history=True),
        }
        staff = guild.get_role(s["staff_role"]) if s["staff_role"] else None
        if staff:
            ow[staff] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        name = re.sub(r"[^a-z0-9]+", "-", f"mail-{user.name}".lower()).strip("-")[:80] or "mail"
        ch = await guild.create_text_channel(name, category=self.category(guild), overwrites=ow,
                                             topic=f"modmail:{user.id} | {user}", reason="Modmail thread")
        s.setdefault("mm_threads", {})[str(ch.id)] = user.id
        _save_store(self.bot)
        member = guild.get_member(user.id)
        e = E("New modmail thread", f"{user.mention} (`{user.id}`)" + (f"\nOpened by {opened_by.mention}" if opened_by else ""), color=BLUE)
        e.set_thumbnail(url=user.display_avatar.url)
        e.add_field(name="Account created", value=discord.utils.format_dt(user.created_at, "R"))
        if member and member.joined_at:
            e.add_field(name="Joined", value=discord.utils.format_dt(member.joined_at, "R"))
        e.add_field(name="Past cases", value=str(len(user_cases(self.bot, guild.id, user.id))))
        if member:
            roles = [r.mention for r in reversed(member.roles) if not r.is_default()]
            e.add_field(name="Roles", value=" ".join(roles[:10]) or "None", inline=False)
        e.set_footer(text=f"Plain messages here are staff-only notes. Use {PREFIX}reply to answer the user.")
        await ch.send(content=(staff.mention if staff else None), embed=e, allowed_mentions=discord.AllowedMentions(roles=True))
        return ch

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        settings = self.bot.settings(channel.guild.id)
        threads = settings.setdefault("mm_threads", {})
        if threads.pop(str(channel.id), None) is not None:
            _save_store(self.bot)

    # ---- user side (DMs) -------------------------------------------------------------------
    @commands.Cog.listener()
    async def on_message(self, msg: discord.Message):
        if msg.guild is not None or msg.author.bot:
            return
        guild = self.find_guild(msg.author.id)
        if guild is None:
            return await msg.channel.send("Modmail isn't set up, or you share no server with me.")
        if msg.author.id in self.bot.store.d["mm_blocked"]:
            return await msg.channel.send("You can't use modmail.")
        ch = self.find_thread(guild, msg.author.id)
        new = ch is None
        try:
            if new:
                ch = await self.create_thread(guild, msg.author)
            e = E(None, msg.content or "", color=BLUE)
            e.set_author(name=str(msg.author), icon_url=msg.author.display_avatar.url)
            if msg.attachments:
                e.add_field(name="Attachments", value="\n".join(a.url for a in msg.attachments)[:1000], inline=False)
            await ch.send(embed=e)
        except discord.HTTPException:
            return await msg.channel.send("❌ I couldn't deliver your message. Please try again later.")
        with contextlib.suppress(discord.HTTPException):
            await msg.add_reaction("✅")
        if new:
            await msg.channel.send(embed=E("Message sent", "Staff have been notified and will reply here. "
                                                           "Anything you send me is forwarded to them.", color=GREEN))
        if getattr(self.bot, "_modmail_pending_store_save", False):
            await msg.channel.send(
                "⚠️ Your message was delivered, but I couldn't save the Modmail thread metadata. "
                "I'll retry automatically; if the bot restarts before storage recovers, staff may need to reopen the thread."
            )

    # ---- staff side ------------------------------------------------------------------------
    async def _reply(self, ctx, message: str, anon: bool):
        uid = thread_user(ctx.channel, self.bot)
        if uid is None:
            return await ctx.reply("Use this inside a modmail thread.", ephemeral=True)
        if ctx.message and ctx.message.attachments and not ctx.interaction:
            message = (message + "\n" + "\n".join(a.url for a in ctx.message.attachments)).strip()
        name = "Staff" if anon else str(ctx.author)
        icon = ctx.guild.icon.url if (anon and ctx.guild.icon) else ctx.author.display_avatar.url
        try:
            user = await self.bot.fetch_user(uid)
            out = E(None, message, color=GREEN)
            out.set_author(name=name, icon_url=icon)
            out.set_footer(text=ctx.guild.name)
            await user.send(embed=out)
        except discord.HTTPException:
            return await ctx.reply("❌ I couldn't DM that user (they left or closed their DMs).")
        shown = E(None, message, color=GREEN)
        shown.set_author(name=f"{ctx.author}{' (anonymous)' if anon else ''}", icon_url=ctx.author.display_avatar.url)
        if ctx.interaction:
            await ctx.reply(embed=shown)
        else:
            await ctx.channel.send(embed=shown)
            with contextlib.suppress(discord.HTTPException):
                await ctx.message.delete()

    @commands.command(name="reply", aliases=["r"], description="Reply to the user in this modmail thread")
    @commands.guild_only()
    @staff_only("modmail")
    async def reply_cmd(self, ctx, *, message: str):
        await self._reply(ctx, message, anon=False)

    @commands.command(name="areply", description="Reply anonymously in this modmail thread")
    @commands.guild_only()
    @staff_only("modmail")
    async def areply_cmd(self, ctx, *, message: str):
        await self._reply(ctx, message, anon=True)

    @commands.command(name="close", description="Close this modmail thread and save a transcript")
    @commands.guild_only()
    @staff_only("modmail")
    async def close_cmd(self, ctx, *, reason: Optional[str] = None):
        uid = thread_user(ctx.channel, self.bot)
        if uid is None:
            return await ctx.reply("Use this inside a modmail thread.", ephemeral=True)
        await ctx.reply("🔒 Closing this thread in 5 seconds...")
        lines = []
        async for m in ctx.channel.history(limit=None, oldest_first=True):
            body = m.content or ""
            for e in m.embeds:
                body += f"[{e.author.name if e.author else 'embed'}] {e.description or ''}"
            if m.attachments:
                body += " " + " ".join(a.url for a in m.attachments)
            lines.append(f"[{m.created_at:%Y-%m-%d %H:%M}] {m.author}: {body}")
        data = io.BytesIO("\n".join(lines).encode("utf-8"))
        await self.bot.log_to(ctx.guild, "mm_log",
                              content=f"📁 Thread with <@{uid}> (`{uid}`) closed by {ctx.author.mention}{': ' + reason if reason else ''}",
                              file=discord.File(data, filename=f"modmail-{uid}.txt"))
        try:
            user = await self.bot.fetch_user(uid)
            await user.send(embed=E("Thread closed", reason or "Your modmail thread was closed. DM me again any time to open a new one.", color=RED))
        except discord.HTTPException:
            pass
        await asyncio.sleep(5)
        with contextlib.suppress(discord.HTTPException):
            await ctx.channel.delete(reason=f"Modmail closed by {ctx.author}")

    @commands.command(description="Block a user from using modmail (or the thread's user if you leave it empty)")
    @commands.guild_only()
    @staff_only("modmail")
    async def block(self, ctx, user: Optional[discord.User] = None):
        uid = user.id if user else thread_user(ctx.channel, self.bot)
        if uid is None:
            return await ctx.reply("Mention a user or use this inside a modmail thread.", ephemeral=True)
        if uid not in self.bot.store.d["mm_blocked"]:
            self.bot.store.d["mm_blocked"].append(uid)
            saved = _save_store(self.bot)
        else:
            saved = not getattr(self.bot, "_modmail_pending_store_save", False)
        suffix = "" if saved else " (storage failed; this may not survive a restart)"
        await ctx.reply(f"🚫 <@{uid}> can no longer use modmail.{suffix}")

    @commands.command(description="Let a blocked user use modmail again")
    @commands.guild_only()
    @staff_only("modmail")
    async def unblock(self, ctx, user: discord.User):
        if user.id in self.bot.store.d["mm_blocked"]:
            self.bot.store.d["mm_blocked"].remove(user.id)
            saved = _save_store(self.bot)
        else:
            saved = not getattr(self.bot, "_modmail_pending_store_save", False)
        suffix = "" if saved else " (storage failed; this may not survive a restart)"
        await ctx.reply(f"✅ {user.mention} can use modmail again.{suffix}")

    @commands.command(description="Open a modmail thread with a member")
    @commands.guild_only()
    @staff_only("modmail")
    async def contact(self, ctx, member: discord.Member):
        if not self.category(ctx.guild):
            return await ctx.reply("Modmail isn't set up. Owner: use `$setup`.", ephemeral=True)
        existing = self.find_thread(ctx.guild, member.id)
        if existing:
            return await ctx.reply(f"A thread already exists: {existing.mention}", ephemeral=True)
        ch = await self.create_thread(ctx.guild, member, opened_by=ctx.author)
        await ctx.reply(f"Thread opened: {ch.mention}. Use `{PREFIX}reply` there to message them.")


async def setup(bot):
    await bot.add_cog(Modmail(bot))
