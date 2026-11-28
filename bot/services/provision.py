"""Zero-config provisioning: creates whatever the bot needs (staff role, log channels, modmail category).

Safe to run any number of times - it only creates what is missing and reuses existing roles/channels by name.
Never raises; problems are returned as text so they can be shown to the server owner."""
from __future__ import annotations

import logging

import discord

log = logging.getLogger(__name__)
PO = discord.PermissionOverwrite
STAFF_NAMES = {"staff", "moderator", "moderators", "mod", "mods", "staff team"}
REQUIRED = {"manage_roles": "Manage Roles", "manage_channels": "Manage Channels", "kick_members": "Kick Members",
            "ban_members": "Ban Members", "moderate_members": "Timeout Members", "manage_messages": "Manage Messages",
            "view_audit_log": "View Audit Log", "read_message_history": "Read Message History",
            "send_messages": "Send Messages", "embed_links": "Embed Links"}


def missing_permissions(guild: discord.Guild) -> list[str]:
    p = guild.me.guild_permissions
    return [] if p.administrator else [label for attr, label in REQUIRED.items() if not getattr(p, attr)]


async def ensure_guild(bot, guild: discord.Guild) -> tuple[list[str], list[str]]:
    """Returns (what was created / linked, problems)."""
    made, problems = [], []
    s, me = bot.settings(guild.id), guild.me
    p = me.guild_permissions
    can_roles, can_channels = p.administrator or p.manage_roles, p.administrator or p.manage_channels
    try:
        staff = guild.get_role(s["staff_role"]) if s["staff_role"] else None
        if staff is None:
            if can_roles:
                staff = next((r for r in guild.roles if r.name.lower() in STAFF_NAMES and not r.managed and not r.is_default()), None)
                if staff:
                    made.append(f"linked existing role {staff.mention} as the staff role")
                else:
                    staff = await guild.create_role(name="Staff", reason="Auto-setup")
                    made.append(f"created role {staff.mention}")
                s["staff_role"] = staff.id
            else:
                problems.append("No staff role (I need **Manage Roles** to create one).")
        if not can_channels:
            problems.append("I can't create log channels / the modmail category (I need **Manage Channels**).")
            return made, problems

        base = {guild.default_role: PO(view_channel=False),
                me: PO(view_channel=True, send_messages=True, embed_links=True, read_message_history=True)}
        if staff:
            base[staff] = PO(view_channel=True, send_messages=True, read_message_history=True)

        logs = discord.utils.get(guild.categories, name="Bot Logs")
        if logs is None:
            logs = await guild.create_category("Bot Logs", overwrites=base, reason="Auto-setup")
            made.append("created category **Bot Logs** (staff only)")
        for key, name in (("mod_log", "mod-log"), ("msg_log", "message-log"), ("mm_log", "modmail-logs")):
            ch = guild.get_channel(s[key]) if s[key] else None
            if not isinstance(ch, discord.TextChannel):
                ch = discord.utils.get(logs.text_channels, name=name) or await guild.create_text_channel(name, category=logs, reason="Auto-setup")
                s[key] = ch.id
                made.append(f"created {ch.mention}")

        mm = guild.get_channel(s["mm_category"]) if s["mm_category"] else None
        if not isinstance(mm, discord.CategoryChannel):
            mm = discord.utils.get(guild.categories, name="Modmail")
            if mm is None:
                ow = dict(base)
                ow[me] = PO(view_channel=True, send_messages=True, embed_links=True, read_message_history=True, manage_channels=True)
                mm = await guild.create_category("Modmail", overwrites=ow, reason="Auto-setup")
                made.append("created category **Modmail**")
            s["mm_category"] = mm.id
    except discord.Forbidden:
        problems.append("Discord refused part of the setup - move my role higher and give me Manage Roles + Manage Channels.")
    except discord.HTTPException as e:
        problems.append(f"Discord error during setup: {e}")
    finally:
        bot.store.save()
    return made, problems
