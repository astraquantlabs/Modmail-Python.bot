"""Shared moderation logic: cases, hierarchy checks, and every punishment.

Used by the /mod panel, the slash/prefix commands, automod and anti-nuke so they all behave the same."""
from __future__ import annotations

import asyncio
import contextlib
import time
from datetime import timedelta
from typing import Optional

import discord

from bot.config import APPEAL_URL, MAX_TIMEOUT, ORANGE, OWNER_IDS, PURGE_SCAN, RED
from bot.utils.helpers import E, dm, human

META = {   # action -> (emoji, past tense, colour)
    "warn": ("⚠️", "warned", 0xF1C40F),
    "timeout": ("🔇", "timed out", ORANGE),
    "unmute": ("🔊", "unmuted", 0x2ECC71),
    "kick": ("👢", "kicked", ORANGE),
    "ban": ("🔨", "banned", RED),
    "unban": ("🔓", "unbanned", 0x2ECC71),
    "jail": ("⛓️", "jailed", 0x95A5A6),
    "unjail": ("🔓", "unjailed", 0x2ECC71),
}

_tasks: set = set()


# ---- cases -----------------------------------------------------------------------------------
def add_case(bot, guild_id: int, user_id: int, mod_id: int, action: str, reason: str) -> int:
    cases = bot.store.d["cases"]
    cid = (cases[-1]["id"] + 1) if cases else 1
    cases.append({"id": cid, "guild": guild_id, "user": user_id, "mod": mod_id,
                  "action": action, "reason": reason, "at": int(time.time())})
    bot.store.save()
    return cid


def user_cases(bot, guild_id: int, user_id: int) -> list[dict]:
    return [c for c in bot.store.d["cases"] if c["guild"] == guild_id and c["user"] == user_id]


# ---- checks ----------------------------------------------------------------------------------
def can_act(bot, mod: Optional[discord.Member], target: discord.Member) -> Optional[str]:
    """Returns a human readable problem, or None when the action is allowed. mod=None means 'the bot itself'."""
    g = target.guild
    if target.id == bot.user.id or target.id in OWNER_IDS or target.id == g.owner_id:
        return "That user is protected."
    if mod is not None:
        if target.id == mod.id:
            return "You can't moderate yourself."
        if mod.id not in OWNER_IDS and mod.id != g.owner_id and target.top_role >= mod.top_role:
            return "Their top role is equal to or higher than yours."
    if target.top_role >= g.me.top_role:
        return "My top role isn't high enough for that."
    return None


# ---- embeds ----------------------------------------------------------------------------------
def appeal_view() -> Optional[discord.ui.View]:
    if not APPEAL_URL:
        return None
    v = discord.ui.View()
    v.add_item(discord.ui.Button(label="Appeal", url=APPEAL_URL))
    return v


def infraction_dm(guild, action: str, reason: str, duration: int | None = None, auto: bool = False) -> discord.Embed:
    emoji, past, color = META[action]
    e = E(f"{emoji} You were {past}", f"**Server:** {guild.name}\n**Reason:** {reason}", color=color)
    if duration:
        e.add_field(name="Duration", value=human(duration))
    e.set_footer(text="This was an automated action." if auto else "If this was a mistake, contact the staff via modmail (DM me).")
    return e


async def log_case(bot, guild, cid: int, action: str, target, mod, reason: str, duration: int | None = None):
    emoji, past, color = META[action]
    e = E(f"{emoji} Case #{cid} - {action}", color=color)
    e.add_field(name="User", value=f"{target} (`{target.id}`)")
    e.add_field(name="Moderator", value=f"{mod.mention if hasattr(mod, 'mention') else mod}")
    if duration:
        e.add_field(name="Duration", value=human(duration))
    e.add_field(name="Reason", value=reason[:1000], inline=False)
    e.timestamp = discord.utils.utcnow()
    await bot.log_to(guild, "mod_log", e)


# ---- background helpers ----------------------------------------------------------------------
async def purge_user(guild: discord.Guild, user_id: int):
    """Delete a user's recent messages in every channel (used after a kick)."""
    for ch in guild.text_channels:
        if not ch.permissions_for(guild.me).manage_messages:
            continue
        with contextlib.suppress(discord.HTTPException):
            await ch.purge(limit=PURGE_SCAN, check=lambda m: m.author.id == user_id)


async def get_jail_role(guild: discord.Guild) -> discord.Role:
    role = discord.utils.get(guild.roles, name="Jailed")
    if role:
        return role
    role = await guild.create_role(name="Jailed", colour=discord.Colour.dark_grey(), reason="Jail role")
    for ch in guild.channels:
        with contextlib.suppress(discord.HTTPException):
            await ch.set_permissions(role, view_channel=False, send_messages=False, connect=False)
    with contextlib.suppress(discord.HTTPException):
        ow = {guild.default_role: discord.PermissionOverwrite(view_channel=False),
              role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)}
        await guild.create_text_channel("jail", overwrites=ow, reason="Jail channel")
    return role


# ---- the one entry point ---------------------------------------------------------------------
async def perform(bot, guild: discord.Guild, mod, target: discord.Member, action: str, reason: str | None,
                  duration: int | None = None, *, auto: bool = False, delete_seconds: int = 0, purge: bool = True) -> str:
    """Run a moderation action and return the text to show the moderator.

    `mod` is a Member, or bot.user when `auto=True` (automod / anti-nuke)."""
    problem = can_act(bot, None if auto else mod, target)
    if problem:
        return f"❌ {problem}"
    reason = (reason or "No reason provided").strip()[:400]
    audit = f"{mod} ({mod.id}): {reason}"
    try:
        if action == "warn":
            cid = add_case(bot, guild.id, target.id, mod.id, "warn", reason)
            await dm(target, embed=infraction_dm(guild, "warn", reason, auto=auto))
            await log_case(bot, guild, cid, "warn", target, mod, reason)
            return f"⚠️ Warned {target.mention} (case #{cid})."

        if action == "timeout":
            if not duration:
                return "❌ Invalid duration. Use e.g. `10m`, `2h`, `1d`."
            duration = min(duration, MAX_TIMEOUT)
            await target.timeout(timedelta(seconds=duration), reason=audit)
            cid = add_case(bot, guild.id, target.id, mod.id, f"timeout {human(duration)}", reason)
            await dm(target, embed=infraction_dm(guild, "timeout", reason, duration, auto))
            await log_case(bot, guild, cid, "timeout", target, mod, reason, duration)
            return f"🔇 Timed out {target.mention} for {human(duration)} (case #{cid})."

        if action == "unmute":
            await target.timeout(None, reason=audit)
            cid = add_case(bot, guild.id, target.id, mod.id, "unmute", reason)
            await log_case(bot, guild, cid, "unmute", target, mod, reason)
            return f"🔊 Unmuted {target.mention} (case #{cid})."

        if action == "kick":
            uid = target.id
            # Perform the Discord action first. A failed kick must not send a
            # notification claiming that the member was removed.
            await guild.kick(target, reason=audit)
            await dm(target, embed=infraction_dm(guild, "kick", reason, auto=auto), view=appeal_view())
            cid = add_case(bot, guild.id, uid, mod.id, "kick", reason)
            await log_case(bot, guild, cid, "kick", target, mod, reason)
            if purge:
                task = asyncio.create_task(purge_user(guild, uid))
                _tasks.add(task)                      # keep a reference so it isn't garbage-collected mid-run
                task.add_done_callback(_tasks.discard)
                return f"👢 Kicked **{target}** (case #{cid}). Deleting their messages in the background."
            return f"👢 Kicked **{target}** (case #{cid})."

        if action == "ban":
            uid = target.id
            # Notify only after Discord confirms the ban succeeded.
            await guild.ban(target, reason=audit, delete_message_seconds=delete_seconds)
            await dm(target, embed=infraction_dm(guild, "ban", reason, auto=auto), view=appeal_view())
            cid = add_case(bot, guild.id, uid, mod.id, "ban", reason)
            await log_case(bot, guild, cid, "ban", target, mod, reason)
            return f"🔨 Banned **{target}** (case #{cid})."

        if action == "jail":
            key = f"{guild.id}:{target.id}"
            if key in bot.store.d["jail"]:
                return "❌ Already jailed."
            jail = await get_jail_role(guild)
            roles = [r for r in target.roles if not r.is_default() and not r.managed and r < guild.me.top_role and r != jail]
            bot.store.d["jail"][key] = [r.id for r in roles]
            bot.store.save()
            if roles:
                await target.remove_roles(*roles, reason=audit)
            await target.add_roles(jail, reason=audit)
            cid = add_case(bot, guild.id, target.id, mod.id, "jail", reason)
            await log_case(bot, guild, cid, "jail", target, mod, reason)
            return f"⛓️ Jailed {target.mention} (case #{cid})."

        if action == "unjail":
            key = f"{guild.id}:{target.id}"
            if key not in bot.store.d["jail"]:
                return "❌ That user isn't jailed."
            jail = discord.utils.get(guild.roles, name="Jailed")
            if jail and jail in target.roles:
                await target.remove_roles(jail, reason=audit)
            back = [guild.get_role(i) for i in bot.store.d["jail"].pop(key)]
            back = [r for r in back if r and r < guild.me.top_role]
            if back:
                await target.add_roles(*back, reason=audit)
            bot.store.save()
            cid = add_case(bot, guild.id, target.id, mod.id, "unjail", reason)
            await log_case(bot, guild, cid, "unjail", target, mod, reason)
            return f"🔓 Unjailed {target.mention} (case #{cid})."

    except discord.Forbidden:
        return "❌ I don't have permission to do that."
    except discord.HTTPException as e:
        return f"❌ Discord error: {e}"
    return "❌ Unknown action."


async def ban_by_id(bot, guild: discord.Guild, mod, user_id: int, reason: str | None) -> str:
    """Ban someone who may not be in the server (Tortoise's ban_with_id)."""
    member = guild.get_member(user_id)
    if member:
        return await perform(bot, guild, mod, member, "ban", reason)
    if user_id in OWNER_IDS or user_id in (guild.owner_id, bot.user.id):
        return "❌ That user is protected."
    reason = (reason or "No reason provided").strip()[:400]
    try:
        user = await bot.fetch_user(user_id)
    except discord.HTTPException:
        return "❌ Could not find a user with that ID."
    try:
        await guild.ban(user, reason=f"{mod} ({mod.id}): {reason}")
    except discord.Forbidden:
        return "❌ I don't have permission to do that."
    except discord.HTTPException as e:
        return f"❌ Discord error: {e}"
    cid = add_case(bot, guild.id, user.id, mod.id, "ban", reason)
    await log_case(bot, guild, cid, "ban", user, mod, reason)
    return f"🔨 Banned **{user}** (`{user.id}`) (case #{cid})."


async def unban(bot, guild: discord.Guild, mod, user_id: int, reason: str | None) -> str:
    reason = (reason or "No reason provided").strip()[:400]
    try:
        user = await bot.fetch_user(user_id)
        await guild.unban(user, reason=f"{mod} ({mod.id}): {reason}")
    except discord.NotFound:
        return "❌ That user isn't banned (or doesn't exist)."
    except discord.Forbidden:
        return "❌ I don't have permission to do that."
    except discord.HTTPException as e:
        return f"❌ Discord error: {e}"
    cid = add_case(bot, guild.id, user.id, mod.id, "unban", reason)
    await log_case(bot, guild, cid, "unban", user, mod, reason)
    return f"🔓 Unbanned **{user}** (case #{cid})."
