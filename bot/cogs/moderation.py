"""Moderation = ONE slash command:  /mod @user

Everything else (warn, timeout, kick, ban, jail, unjail, unmute, cases, delete messages, modmail, ban/unban by ID)
is a button inside the panel. `/mod` with nobody selected opens channel tools (clear messages, slowmode, say).
Every action creates a case and is posted to the mod-log channel."""
from __future__ import annotations

import asyncio
import contextlib
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from bot.config import ORANGE
from bot.services import moderation as svc
from bot.utils.checks import staff_only
from bot.utils.helpers import E, parse_duration


# ---- embeds -----------------------------------------------------------------------------------
def member_embed(bot, member: discord.Member) -> discord.Embed:
    cases = svc.user_cases(bot, member.guild.id, member.id)
    warns = sum(1 for c in cases if c["action"] == "warn")
    jailed = f"{member.guild.id}:{member.id}" in bot.store.d["jail"]
    e = E("Moderation Panel", f"Target: {member.mention} (`{member.id}`)", color=ORANGE)
    e.set_thumbnail(url=member.display_avatar.url)
    e.add_field(name="Account created", value=discord.utils.format_dt(member.created_at, "R"))
    if member.joined_at:
        e.add_field(name="Joined", value=discord.utils.format_dt(member.joined_at, "R"))
    e.add_field(name="Top role", value=member.top_role.mention)
    e.add_field(name="Warnings", value=str(warns))
    e.add_field(name="Total cases", value=str(len(cases)))
    status = []
    if member.is_timed_out():
        status.append("🔇 Timed out")
    if jailed:
        status.append("⛓️ Jailed")
    e.add_field(name="Status", value=", ".join(status) or "✅ Normal")
    return e


async def user_embed(bot, guild: discord.Guild, user: discord.User) -> discord.Embed:
    """Panel for someone who is NOT in the server (banned, left, or just an ID)."""
    cases = svc.user_cases(bot, guild.id, user.id)
    e = E("Moderation Panel", f"Target: {user.mention} (`{user.id}`)\n⚠️ Not in this server", color=ORANGE)
    e.set_thumbnail(url=user.display_avatar.url)
    e.add_field(name="Account created", value=discord.utils.format_dt(user.created_at, "R"))
    e.add_field(name="Total cases", value=str(len(cases)))
    try:
        ban = await guild.fetch_ban(user)
        status = f"🔨 Banned: {(ban.reason or 'no reason')[:120]}"
    except discord.NotFound:
        status = "✅ Not banned"
    except discord.HTTPException:
        status = "❓ Couldn't check bans"
    e.add_field(name="Ban status", value=status, inline=False)
    return e


async def render(bot, guild: discord.Guild, target_id: int):
    """Returns (embed, view) for the right kind of panel: in the server, or not."""
    member = guild.get_member(target_id)
    if member:
        return member_embed(bot, member), MemberPanel(bot, target_id)
    try:
        user = await bot.fetch_user(target_id)
    except discord.HTTPException:
        return E("User not found", "I couldn't find a Discord user with that ID."), None
    return await user_embed(bot, guild, user), UserPanel(bot, target_id)


async def refresh(bot, interaction: discord.Interaction, target_id: int):
    """Redraw the panel after an action (works for ephemeral and normal panels)."""
    embed, view = await render(bot, interaction.guild, target_id)
    with contextlib.suppress(discord.HTTPException):
        await interaction.edit_original_response(embed=embed, view=view)


def cases_embed(bot, guild_id: int, target_id: int) -> Optional[discord.Embed]:
    cases = svc.user_cases(bot, guild_id, target_id)
    if not cases:
        return None
    lines = [f"**#{c['id']}** `{c['action']}` - {c['reason'][:80]} (<@{c['mod']}>, <t:{c['at']}:R>)" for c in reversed(cases[-12:])]
    e = E("Cases", "\n".join(lines))
    e.set_footer(text=f"{len(cases)} total • showing latest {min(12, len(cases))}")
    return e


# ---- modals -----------------------------------------------------------------------------------
class ActionModal(discord.ui.Modal):
    reason = discord.ui.TextInput(label="Reason", style=discord.TextStyle.paragraph, required=False,
                                  max_length=400, placeholder="No reason provided")

    def __init__(self, bot, target_id: int, action: str, with_duration: bool = False):
        super().__init__(title={"banid": "Ban", "unban": "Unban"}.get(action, action.title()))
        self.bot, self.target_id, self.action, self.duration = bot, target_id, action, None
        if with_duration:
            self.duration = discord.ui.TextInput(label="Duration (10m, 2h, 1d)", default="10m", max_length=20)
            self.add_item(self.duration)

    async def on_submit(self, interaction: discord.Interaction):
        bot, guild = self.bot, interaction.guild
        await interaction.response.defer(ephemeral=True)
        if self.action == "banid":
            msg = await svc.ban_by_id(bot, guild, interaction.user, self.target_id, self.reason.value)
        elif self.action == "unban":
            msg = await svc.unban(bot, guild, interaction.user, self.target_id, self.reason.value)
        else:
            target = guild.get_member(self.target_id)
            if not target:
                msg = "❌ Member is no longer in the server."
            else:
                dur = parse_duration(self.duration.value) if self.duration else None
                msg = await svc.perform(bot, guild, interaction.user, target, self.action, self.reason.value, dur)
        await interaction.followup.send(msg, ephemeral=True)
        await refresh(bot, interaction, self.target_id)


class ToolModal(discord.ui.Modal):
    CONFIG = {   # kind: (title, label, default, long text?)
        "clear": ("Clear messages", "How many messages? (1-100)", "10", False),
        "slowmode": ("Slowmode", "Seconds (0 = off, max 21600)", "5", False),
        "say": ("Say something", "Message to send in this channel", None, True),
    }

    def __init__(self, bot, kind: str):
        title, label, default, long = self.CONFIG[kind]
        super().__init__(title=title)
        self.bot, self.kind = bot, kind
        self.field = discord.ui.TextInput(label=label, default=default, max_length=1900 if long else 6,
                                          style=discord.TextStyle.paragraph if long else discord.TextStyle.short)
        self.add_item(self.field)

    async def on_submit(self, interaction: discord.Interaction):
        ch, text = interaction.channel, self.field.value.strip()
        await interaction.response.defer(ephemeral=True)
        try:
            if self.kind == "say":
                if not text:
                    msg = "❌ Empty message."
                else:
                    await ch.send(text[:2000])
                    msg = f"✅ Sent in {ch.mention}."
            elif not text.isdigit():
                msg = "❌ Enter a number."
            elif self.kind == "clear":
                n = int(text)
                if not 1 <= n <= 100:
                    msg = "❌ Pick a number from 1 to 100."
                else:
                    deleted = await ch.purge(limit=n)
                    msg = f"🧹 Cleared {len(deleted)} messages."
                    await self.bot.log_to(interaction.guild, "mod_log", E(
                        "🧹 Messages cleared", f"{interaction.user.mention} cleared **{len(deleted)}** messages in {ch.mention}", color=ORANGE))
            else:
                n = int(text)
                if n > 21600:
                    msg = "❌ Maximum is 21600 seconds."
                else:
                    await ch.edit(slowmode_delay=n, reason=f"{interaction.user}: slowmode")
                    msg = "🐢 Slowmode disabled." if n == 0 else f"🐢 Slowmode set to {n}s."
        except discord.Forbidden:
            msg = "❌ I'm missing permissions in this channel."
        except (discord.HTTPException, AttributeError):
            msg = "❌ That doesn't work in this kind of channel."
        await interaction.followup.send(msg, ephemeral=True)


# ---- panels -----------------------------------------------------------------------------------
class BasePanel(discord.ui.View):
    def __init__(self, bot, target_id: int | None = None):
        super().__init__(timeout=900)
        self.bot, self.target_id = bot, target_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not self.bot.has_staff_permission(interaction.user, "moderation"):
            await interaction.response.send_message("Staff only.", ephemeral=True)
            return False
        return True

    async def show_cases(self, interaction: discord.Interaction):
        e = cases_embed(self.bot, interaction.guild.id, self.target_id)
        if e is None:
            return await interaction.response.send_message("No cases for this user.", ephemeral=True)
        await interaction.response.send_message(embed=e, ephemeral=True)

    async def do_refresh(self, interaction: discord.Interaction):
        embed, view = await render(self.bot, interaction.guild, self.target_id)
        await interaction.response.edit_message(embed=embed, view=view)

    async def do_close(self, interaction: discord.Interaction):
        await interaction.response.edit_message(content="🔒 Panel closed.", embed=None, view=None)
        self.stop()


class MemberPanel(BasePanel):
    """For someone who is in the server."""

    async def quick(self, interaction: discord.Interaction, action: str):
        target = interaction.guild.get_member(self.target_id)
        if not target:
            return await interaction.response.send_message("❌ Member left the server.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        msg = await svc.perform(self.bot, interaction.guild, interaction.user, target, action, f"Panel {action}")
        await interaction.followup.send(msg, ephemeral=True)
        await refresh(self.bot, interaction, self.target_id)

    @discord.ui.button(label="Warn", style=discord.ButtonStyle.primary, row=0)
    async def warn_b(self, interaction, button):
        await interaction.response.send_modal(ActionModal(self.bot, self.target_id, "warn"))

    @discord.ui.button(label="Timeout", style=discord.ButtonStyle.primary, row=0)
    async def timeout_b(self, interaction, button):
        await interaction.response.send_modal(ActionModal(self.bot, self.target_id, "timeout", with_duration=True))

    @discord.ui.button(label="Kick", style=discord.ButtonStyle.danger, row=0)
    async def kick_b(self, interaction, button):
        await interaction.response.send_modal(ActionModal(self.bot, self.target_id, "kick"))

    @discord.ui.button(label="Ban", style=discord.ButtonStyle.danger, row=0)
    async def ban_b(self, interaction, button):
        await interaction.response.send_modal(ActionModal(self.bot, self.target_id, "ban"))

    @discord.ui.button(label="Cases", style=discord.ButtonStyle.secondary, row=0)
    async def cases_b(self, interaction, button):
        await self.show_cases(interaction)

    @discord.ui.button(label="Jail", style=discord.ButtonStyle.secondary, row=1)
    async def jail_b(self, interaction, button):
        await self.quick(interaction, "jail")

    @discord.ui.button(label="Unjail", style=discord.ButtonStyle.secondary, row=1)
    async def unjail_b(self, interaction, button):
        await self.quick(interaction, "unjail")

    @discord.ui.button(label="Unmute", style=discord.ButtonStyle.success, row=1)
    async def unmute_b(self, interaction, button):
        await self.quick(interaction, "unmute")

    @discord.ui.button(label="Delete msgs", style=discord.ButtonStyle.secondary, row=1)
    async def purge_b(self, interaction, button):
        await interaction.response.send_message("🧹 Deleting their recent messages in the background...", ephemeral=True)
        asyncio.create_task(svc.purge_user(interaction.guild, self.target_id))

    @discord.ui.button(label="Modmail", style=discord.ButtonStyle.secondary, row=1)
    async def modmail_b(self, interaction, button):
        cog, guild = self.bot.get_cog("Modmail"), interaction.guild
        member = guild.get_member(self.target_id)
        if cog is None or cog.category(guild) is None:
            return await interaction.response.send_message("Modmail isn't set up. Owner: run `$setup`.", ephemeral=True)
        if member is None:
            return await interaction.response.send_message("❌ Member left the server.", ephemeral=True)
        existing = cog.find_thread(guild, member.id)
        if existing:
            return await interaction.response.send_message(f"A thread already exists: {existing.mention}", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            ch = await cog.create_thread(guild, member, opened_by=interaction.user)
            await interaction.followup.send(f"✅ Thread opened: {ch.mention}. Use `!reply` there to message them.", ephemeral=True)
        except discord.HTTPException:
            await interaction.followup.send("❌ I couldn't create the thread (check my permissions).", ephemeral=True)

    @discord.ui.button(label="Refresh", style=discord.ButtonStyle.secondary, row=2)
    async def refresh_b(self, interaction, button):
        await self.do_refresh(interaction)

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, row=2)
    async def close_b(self, interaction, button):
        await self.do_close(interaction)


class UserPanel(BasePanel):
    """For someone who is NOT in the server: ban by ID, unban, cases."""

    @discord.ui.button(label="Ban", style=discord.ButtonStyle.danger, row=0)
    async def ban_b(self, interaction, button):
        await interaction.response.send_modal(ActionModal(self.bot, self.target_id, "banid"))

    @discord.ui.button(label="Unban", style=discord.ButtonStyle.success, row=0)
    async def unban_b(self, interaction, button):
        await interaction.response.send_modal(ActionModal(self.bot, self.target_id, "unban"))

    @discord.ui.button(label="Cases", style=discord.ButtonStyle.secondary, row=0)
    async def cases_b(self, interaction, button):
        await self.show_cases(interaction)

    @discord.ui.button(label="Refresh", style=discord.ButtonStyle.secondary, row=1)
    async def refresh_b(self, interaction, button):
        await self.do_refresh(interaction)

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, row=1)
    async def close_b(self, interaction, button):
        await self.do_close(interaction)


class ToolsPanel(BasePanel):
    """Opened by /mod with nobody selected: tools for the current channel."""

    @discord.ui.button(label="Clear messages", style=discord.ButtonStyle.primary, row=0)
    async def clear_b(self, interaction, button):
        await interaction.response.send_modal(ToolModal(self.bot, "clear"))

    @discord.ui.button(label="Slowmode", style=discord.ButtonStyle.primary, row=0)
    async def slow_b(self, interaction, button):
        await interaction.response.send_modal(ToolModal(self.bot, "slowmode"))

    @discord.ui.button(label="Say", style=discord.ButtonStyle.secondary, row=0)
    async def say_b(self, interaction, button):
        await interaction.response.send_modal(ToolModal(self.bot, "say"))

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, row=0)
    async def close_b(self, interaction, button):
        await self.do_close(interaction)


# ---- the one command --------------------------------------------------------------------------
class Moderation(commands.Cog, name="Moderation"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="mod", description="Staff: moderation panel for a user (no user = channel tools)")
    @app_commands.describe(user="Member or user to moderate. Leave empty for channel tools (clear, slowmode, say).")
    @app_commands.default_permissions(moderate_members=True)
    @commands.guild_only()
    @staff_only("moderation")
    async def mod_cmd(self, ctx, user: Optional[discord.User] = None):
        if user is None:
            e = E("Channel tools", f"Tools for {ctx.channel.mention}. To moderate someone use `/mod @user`.", color=ORANGE)
            return await ctx.reply(embed=e, view=ToolsPanel(self.bot), ephemeral=True)
        embed, view = await render(self.bot, ctx.guild, user.id)
        if view is None:
            return await ctx.reply(embed=embed, ephemeral=True)
        await ctx.reply(embed=embed, view=view, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
