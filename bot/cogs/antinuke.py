"""Anti-nuke protection using verified Discord audit-log attribution."""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from datetime import timezone
from typing import Optional

import discord
from discord.ext import commands

from bot.config import OWNER_IDS
from bot.services.moderation import add_case, perform
from bot.services.security_audit import record_security_event
from bot.services.security_engine import is_dangerous_role_update, newly_granted_dangerous_permissions
from bot.services.security_policy import (
    DEFAULT_SECURITY_POLICY,
    evaluate_security_event,
    get_security_policy,
    is_trusted_actor,
)


class AntiNuke(commands.Cog, name="AntiNuke"):
    def __init__(self, bot):
        self.bot = bot
        self.log = defaultdict(deque)
        self.seen: deque[int] = deque(maxlen=500)
        self._audit_lock = asyncio.Lock()
        self._enforcing: set[tuple[int, int]] = set()

    def _policy(self, guild_id: int) -> dict:
        settings = self.bot.settings(guild_id) if hasattr(self.bot, "settings") else {}
        return get_security_policy(settings or {"security": DEFAULT_SECURITY_POLICY})

    async def _record(
        self, guild, action: str, *, actor_id: int | None = None,
        target_id: int | None = None, outcome: str, details: str = "",
    ) -> None:
        store = getattr(self.bot, "store", None)
        if store is None:
            return
        try:
            record_security_event(
                store, guild.id, action, actor_id=actor_id, target_id=target_id,
                outcome=outcome, details=details,
            )
        except (OSError, RuntimeError, TypeError, ValueError):
            await self.bot.notify_owner(
                f"⚠️ Security event **{action}** in {guild.name} could not be saved. "
                "Check the bot's persistent data store."
            )

    async def _matching_entry(
        self, guild: discord.Guild, action: discord.AuditLogAction, target_id: int
    ) -> Optional[discord.AuditLogEntry]:
        """Find a recent audit entry for this exact event target."""
        for attempt in range(4):
            try:
                async for entry in guild.audit_logs(limit=10, action=action):
                    created_at = entry.created_at
                    if created_at.tzinfo is None:
                        created_at = created_at.replace(tzinfo=timezone.utc)
                    age = (discord.utils.utcnow() - created_at).total_seconds()
                    if age < -5 or age > 20:
                        continue
                    if getattr(entry.target, "id", None) == target_id:
                        return entry
            except discord.HTTPException:
                return None
            if attempt < 3:
                await asyncio.sleep(0.35 * (attempt + 1))
        return None

    async def guard(
        self, guild: discord.Guild, action: discord.AuditLogAction,
        target_id: int, bot_member: Optional[discord.Member] = None,
    ):
        me = guild.me
        if me is None or not me.guild_permissions.view_audit_log:
            return

        # Never hold the shared bookkeeping lock during Discord audit-log I/O.
        entry = await self._matching_entry(guild, action, target_id)
        if entry is None:
            return
        async with self._audit_lock:
            if entry.id in self.seen:
                return
            self.seen.append(entry.id)

        actor = entry.user
        if actor is None:
            return

        policy = self._policy(guild.id)
        actor_member = guild.get_member(actor.id)
        if actor_member is None and policy["trusted_roles"]:
            try:
                actor_member = await guild.fetch_member(actor.id)
            except discord.HTTPException:
                await self._record(
                    guild, action.name.lower(), actor_id=actor.id, target_id=target_id,
                    outcome="manual_review_required",
                    details="Could not resolve actor membership to verify trusted-role exemptions.",
                )
                await self.bot.notify_owner(
                    f"⚠️ I could not verify the roles of **{actor}** in {guild.name}. "
                    "No automatic punishment was attempted."
                )
                return

        role_ids = [role.id for role in getattr(actor_member, "roles", ())]
        if is_trusted_actor(
            actor.id, role_ids, policy, owner_ids=OWNER_IDS,
            guild_owner_id=guild.owner_id, bot_id=self.bot.user.id,
        ):
            await self._record(
                guild, action.name.lower(), actor_id=actor.id, target_id=target_id,
                outcome="trusted_exempt", details="Actor is an owner or configured trusted identity.",
            )
            return

        if action == discord.AuditLogAction.bot_add:
            if bot_member is None or bot_member.id != target_id:
                return
            if actor_member is None:
                try:
                    actor_member = await guild.fetch_member(actor.id)
                except discord.HTTPException:
                    await self._record(
                        guild, "bot_add", actor_id=actor.id, target_id=target_id,
                        outcome="manual_review_required", details="Could not verify bot inviter.",
                    )
                    await self.bot.notify_owner(
                        f"⚠️ A bot (**{bot_member}**) was added to {guild.name}, but I could not "
                        f"verify inviter **{actor}**. No automatic removal was attempted."
                    )
                    return

            if policy["mode"] == "monitor":
                await self._record(
                    guild, "bot_add", actor_id=actor.id, target_id=target_id,
                    outcome="monitor_only", details="Monitor mode records the event without removing the bot.",
                )
                await self.bot.notify_owner(
                    f"ℹ️ An unauthorised bot (**{bot_member}**) was added to {guild.name} by "
                    f"**{actor}**. Monitor mode is enabled, so no action was taken."
                )
                return

            permissions = actor_member.guild_permissions
            if permissions.administrator or permissions.manage_guild:
                await self._record(
                    guild, "bot_add", actor_id=actor.id, target_id=target_id,
                    outcome="authorised_inviter",
                )
                await self.bot.notify_owner(
                    f"ℹ️ Bot **{bot_member}** was added to {guild.name} by authorised server "
                    f"manager **{actor}**. No action was taken."
                )
                return

            try:
                await guild.kick(bot_member, reason="Anti-nuke: bot added by a non-manager")
            except discord.HTTPException:
                await self._record(
                    guild, "bot_add", actor_id=actor.id, target_id=target_id,
                    outcome="removal_failed",
                )
                await self.bot.notify_owner(
                    f"🛡️ Could not remove bot **{bot_member}** added by **{actor}** in {guild.name}."
                )
                return
            await self._record(
                guild, "bot_add", actor_id=actor.id, target_id=target_id,
                outcome="unauthorised_bot_removed",
            )
            await self.bot.notify_owner(
                f"🛡️ Kicked bot **{bot_member}** added by **{actor}** without Manage Server "
                f"or Administrator in {guild.name}."
            )
            return

        key = (guild.id, actor.id)
        async with self._audit_lock:
            events = self.log[key]
            now = time.monotonic()
            events.append(now)
            while events and now - events[0] > policy["nuke_window"]:
                events.popleft()
            event_count = len(events)
            below_threshold = event_count < policy["nuke_threshold"]
            already_enforcing = key in self._enforcing
            if not below_threshold and not already_enforcing:
                self._enforcing.add(key)

        if below_threshold or already_enforcing:
            await self._record(
                guild, action.name.lower(), actor_id=actor.id, target_id=target_id,
                outcome="observed", details=f"{event_count}/{policy['nuke_threshold']} events",
            )
            return

        try:
            decision = evaluate_security_event(
                policy, event_count, attribution_verified=True,
                actor_trusted=False, high_confidence=actor_member is not None,
            )
            outcome = decision["action"]
            details = (
                f"{event_count} verified destructive events within {policy['nuke_window']} seconds; "
                f"decision={outcome}."
            )

            if outcome == "ban":
                if actor_member is None or actor_member.top_role >= me.top_role:
                    outcome = "alert"
                    details += " Automatic ban skipped because actor membership or role hierarchy was not verified."
                else:
                    try:
                        await guild.ban(actor, reason="Anti-nuke: verified destructive-action threshold")
                    except discord.HTTPException:
                        outcome = "ban_failed"
                        details += " Discord rejected the ban."
                    else:
                        try:
                            add_case(
                                self.bot, guild.id, actor.id, self.bot.user.id,
                                "anti-nuke ban", action.name,
                            )
                        except (OSError, RuntimeError, TypeError):
                            details += " Ban succeeded but the moderation case could not be saved."

            elif outcome == "contain":
                if actor_member is None:
                    outcome = "alert"
                    details += " Timeout skipped because actor membership could not be verified."
                else:
                    result = await perform(
                        self.bot, guild, self.bot.user, actor_member, "timeout",
                        "Anti-nuke: verified destructive-action threshold",
                        decision["duration"], auto=True, purge=False,
                    )
                    if result.startswith("❌"):
                        outcome = "containment_failed"
                        details += f" Timeout failed: {result[:250]}"

            await self._record(
                guild, action.name.lower(), actor_id=actor.id, target_id=target_id,
                outcome=outcome, details=details,
            )
            if outcome in {"alert", "ban_failed", "containment_failed"}:
                await self.bot.notify_owner(
                    f"⚠️ Anti-nuke detected {event_count} verified destructive actions by "
                    f"**{actor}** in {guild.name}. Decision: **{outcome}**. {details}"
                )
            elif outcome in {"ban", "contain"}:
                await self.bot.notify_owner(
                    f"🛡️ Anti-nuke applied **{outcome}** to **{actor}** in {guild.name}. {details}"
                )
        finally:
            async with self._audit_lock:
                self.log[key].clear()
                self._enforcing.discard(key)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            await self.guard(
                member.guild, discord.AuditLogAction.bot_add,
                target_id=member.id, bot_member=member,
            )

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        await self.guard(
            channel.guild, discord.AuditLogAction.channel_create, target_id=channel.id
        )

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        await self.guard(
            channel.guild, discord.AuditLogAction.channel_delete, target_id=channel.id
        )

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        await self.guard(role.guild, discord.AuditLogAction.role_delete, target_id=role.id)

    @commands.Cog.listener()
    async def on_guild_role_update(self, before: discord.Role, after: discord.Role):
        if not is_dangerous_role_update(before, after):
            return
        permissions = ", ".join(newly_granted_dangerous_permissions(before, after))
        await self.guard(
            after.guild, discord.AuditLogAction.role_update, target_id=after.id
        )
        await self._record(
            after.guild, "dangerous_role_permission_grant", target_id=after.id,
            outcome="detected", details=f"Newly granted permissions: {permissions}",
        )

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        await self.guard(guild, discord.AuditLogAction.ban, target_id=user.id)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        await self.guard(member.guild, discord.AuditLogAction.kick, target_id=member.id)

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel: discord.abc.GuildChannel):
        # This gateway event identifies the channel, not the webhook or actor.
        # Record it for staff review; never use it for automatic punishment.
        await self._record(
            channel.guild, "webhook_change", target_id=channel.id,
            outcome="manual_review_required",
            details="Discord reported webhook changes; this event does not identify the actor.",
        )
        await self.bot.notify_owner(
            f"ℹ️ Webhook changes were reported in #{channel.name} in {channel.guild.name}. "
            "Actor attribution is unavailable from this gateway event; review the audit log."
        )


async def setup(bot):
    await bot.add_cog(AntiNuke(bot))
