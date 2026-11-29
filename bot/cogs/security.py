"""Administrative commands for the per-server security policy and audit history."""
from __future__ import annotations

import copy
import sqlite3

import discord
from discord.ext import commands

from bot.config import BLUE
from bot.services.security_audit import recent_security_events
from bot.services.security_policy import (
    evaluate_security_event,
    get_security_policy,
    update_security_policy,
)
from bot.utils.checks import staff_only


def build_security_status_embed(policy: dict) -> discord.Embed:
    embed = discord.Embed(title="Security Status", color=BLUE)
    embed.add_field(name="Protection mode", value=policy["mode"].title(), inline=True)
    embed.add_field(
        name="Anti-nuke",
        value=f'{policy["nuke_threshold"]} events / {policy["nuke_window"]} seconds',
        inline=True,
    )
    embed.add_field(
        name="Automatic bans",
        value="Enabled (high-confidence events only)" if policy["auto_ban"] else "Disabled by default",
        inline=True,
    )
    containment = policy["containment_action"]
    if containment == "timeout":
        containment = f'Timeout for {policy["timeout_seconds"]} seconds'
    embed.add_field(name="Containment", value=containment.title(), inline=True)
    embed.add_field(
        name="Raid protection",
        value=(
            f'{policy["join_threshold"]} joins / {policy["join_window"]} seconds; '
            f'{policy["raid_duration"] // 60} minute duration; '
            f'accounts younger than {policy["min_account_age_days"]} days are screened'
        ),
        inline=False,
    )
    embed.add_field(
        name="Trusted identities",
        value=f'{len(policy["trusted_users"])} users; {len(policy["trusted_roles"])} roles',
        inline=True,
    )
    return embed


def build_security_logs_embed(events: list[dict]) -> discord.Embed:
    embed = discord.Embed(title="Recent Security Events", color=BLUE)
    if not events:
        embed.description = "No security events have been recorded for this server."
        return embed
    lines = []
    for event in events:
        actor = event.get("actor") or "unknown"
        target = event.get("target") or "unknown"
        details = event.get("details", "")
        line = (
            f'[{event.get("at", "unknown")}] {event.get("action", "event")} — '
            f'{event.get("outcome", "unknown")} — actor {actor} — target {target}'
        )
        if details:
            line += f"\n{details}"
        lines.append(line)
    embed.description = "\n\n".join(lines)[:4000]
    return embed


def can_enable_auto_ban(user_id: int, guild_owner_id: int) -> bool:
    """Only the server owner may opt into automatic permanent bans."""
    return type(user_id) is int and user_id == guild_owner_id


def simulate_security_policy(policy: dict) -> dict:
    """Evaluate a synthetic threshold event; this function never executes actions."""
    return evaluate_security_event(
        policy,
        policy["nuke_threshold"],
        attribution_verified=True,
        high_confidence=True,
    )


class Security(commands.Cog, name="Security"):
    def __init__(self, bot):
        self.bot = bot

    def _policy(self, guild_id: int) -> dict:
        return get_security_policy(self.bot.settings(guild_id))

    async def _save_policy(self, ctx, **updates) -> dict | None:
        settings = self.bot.settings(ctx.guild.id)
        original = copy.deepcopy(settings.get("security"))
        try:
            policy = update_security_policy(settings, **updates)
            self.bot.store.save()
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            if original is None:
                settings.pop("security", None)
            else:
                settings["security"] = original
            await ctx.reply(f"❌ Security settings were not changed: {exc}")
            return None
        return policy

    async def _send_status(self, ctx):
        if not self.bot.has_staff_permission(ctx.author, "automod"):
            return await ctx.reply("❌ Automod staff permission is required to view security status.")
        await ctx.reply(embed=build_security_status_embed(self._policy(ctx.guild.id)))

    @commands.group(name="security", invoke_without_command=True, description="View and configure server security.")
    @commands.guild_only()
    async def security(self, ctx: commands.Context):
        await self._send_status(ctx)

    @security.command(name="status", description="Show the current security configuration.")
    @commands.guild_only()
    @staff_only("automod")
    async def status(self, ctx: commands.Context):
        await ctx.reply(embed=build_security_status_embed(self._policy(ctx.guild.id)))

    @security.command(name="mode", description="Set security mode: monitor or balanced.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def mode(self, ctx: commands.Context, mode: str):
        policy = await self._save_policy(ctx, mode=mode.lower())
        if policy is not None:
            await ctx.reply(f'✅ Security mode set to **{policy["mode"]}**.')

    @security.command(name="threshold", description="Set anti-nuke event threshold and time window.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def threshold(self, ctx: commands.Context, count: int, seconds: int):
        policy = await self._save_policy(ctx, nuke_threshold=count, nuke_window=seconds)
        if policy is not None:
            await ctx.reply(
                f'✅ Anti-nuke threshold set to **{policy["nuke_threshold"]} events** '
                f'in **{policy["nuke_window"]} seconds**.'
            )

    async def _send_trusted_list(self, ctx):
        policy = self._policy(ctx.guild.id)
        await ctx.reply(
            f'Trusted users: {", ".join(map(str, policy["trusted_users"])) or "none"}\\n'
            f'Trusted roles: {", ".join(map(str, policy["trusted_roles"])) or "none"}'
        )

    @security.group(name="trusted", invoke_without_command=True, description="Manage trusted security identities.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def trusted(self, ctx: commands.Context):
        await self._send_trusted_list(ctx)

    @trusted.group(name="user", invoke_without_command=True)
    async def trusted_user(self, ctx: commands.Context):
        await self._send_trusted_list(ctx)

    @trusted_user.command(name="add")
    async def trusted_user_add(self, ctx: commands.Context, user: discord.User):
        policy = self._policy(ctx.guild.id)
        ids = list(policy["trusted_users"])
        if user.id not in ids:
            ids.append(user.id)
        updated = await self._save_policy(ctx, trusted_users=ids)
        if updated is not None:
            await ctx.reply(f"✅ {user} is now trusted by the anti-nuke policy.")

    @trusted_user.command(name="remove")
    async def trusted_user_remove(self, ctx: commands.Context, user: discord.User):
        policy = self._policy(ctx.guild.id)
        ids = [item for item in policy["trusted_users"] if item != user.id]
        updated = await self._save_policy(ctx, trusted_users=ids)
        if updated is not None:
            await ctx.reply(f"✅ {user} was removed from the trusted-user list.")

    @trusted.group(name="role", invoke_without_command=True)
    async def trusted_role(self, ctx: commands.Context):
        await self._send_trusted_list(ctx)

    @trusted_role.command(name="add")
    async def trusted_role_add(self, ctx: commands.Context, role: discord.Role):
        if role.is_default() or role.managed:
            return await ctx.reply("❌ The @everyone and integration-managed roles cannot be trusted.")
        policy = self._policy(ctx.guild.id)
        ids = list(policy["trusted_roles"])
        if role.id not in ids:
            ids.append(role.id)
        updated = await self._save_policy(ctx, trusted_roles=ids)
        if updated is not None:
            await ctx.reply(f"✅ The role {role.mention} is now trusted by the anti-nuke policy.")

    @trusted_role.command(name="remove")
    async def trusted_role_remove(self, ctx: commands.Context, role: discord.Role):
        policy = self._policy(ctx.guild.id)
        ids = [item for item in policy["trusted_roles"] if item != role.id]
        updated = await self._save_policy(ctx, trusted_roles=ids)
        if updated is not None:
            await ctx.reply(f"✅ The role {role.mention} was removed from the trusted-role list.")

    @security.group(name="policy", invoke_without_command=True, description="Configure automatic security actions.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def policy(self, ctx: commands.Context):
        await ctx.reply(embed=build_security_status_embed(self._policy(ctx.guild.id)))

    @policy.command(name="autoban", description="Enable or disable high-confidence automatic anti-nuke bans.")
    async def policy_autoban(self, ctx: commands.Context, state: str):
        value = state.lower()
        if value not in {"on", "off"}:
            return await ctx.reply("Use on or off.")
        if value == "on" and not can_enable_auto_ban(ctx.author.id, ctx.guild.owner_id):
            return await ctx.reply("❌ Only the server owner can enable automatic permanent bans.")
        updated = await self._save_policy(ctx, auto_ban=value == "on")
        if updated is not None:
            await ctx.reply(
                "⚠️ High-confidence automatic bans enabled." if updated["auto_ban"]
                else "✅ Automatic bans disabled."
            )

    @policy.command(name="containment", description="Set threshold containment: none or timeout.")
    async def policy_containment(self, ctx: commands.Context, action: str):
        updated = await self._save_policy(ctx, containment_action=action.lower())
        if updated is not None:
            await ctx.reply(f'✅ Threshold containment set to **{updated["containment_action"]}**.')

    @policy.command(name="timeout", description="Set automatic containment timeout duration in seconds.")
    async def policy_timeout(self, ctx: commands.Context, seconds: int):
        updated = await self._save_policy(ctx, timeout_seconds=seconds)
        if updated is not None:
            await ctx.reply(f'✅ Automatic containment timeout set to **{updated["timeout_seconds"]} seconds**.')

    @policy.command(name="raid", description="Set join-burst threshold and detection window.")
    async def policy_raid(self, ctx: commands.Context, joins: int, seconds: int):
        updated = await self._save_policy(ctx, join_threshold=joins, join_window=seconds)
        if updated is not None:
            await ctx.reply(
                f'✅ Raid threshold set to **{updated["join_threshold"]} joins** '
                f'in **{updated["join_window"]} seconds**.'
            )

    @policy.command(name="raidsettings", description="Set raid-mode duration and minimum account age in days.")
    async def policy_raidsettings(self, ctx: commands.Context, minutes: int, account_age_days: int):
        updated = await self._save_policy(
            ctx, raid_duration=minutes * 60, min_account_age_days=account_age_days
        )
        if updated is not None:
            await ctx.reply(
                f'✅ Raid mode lasts **{updated["raid_duration"] // 60} minutes**; '
                f'young-account screening threshold is **{updated["min_account_age_days"]} days**.'
            )

    @policy.command(name="strikes", description="Set strike expiry and threshold/duration pairs.")
    async def policy_strikes(self, ctx: commands.Context, window: int, *values: int):
        if not values or len(values) % 2:
            return await ctx.reply(
                "Use: !security policy strikes WINDOW THRESHOLD DURATION [THRESHOLD DURATION ...]"
            )
        steps = [list(values[index:index + 2]) for index in range(0, len(values), 2)]
        updated = await self._save_policy(ctx, strike_window=window, strike_steps=steps)
        if updated is not None:
            await ctx.reply(
                f'✅ Strike policy saved: {len(updated["strike_steps"])} escalation levels, '
                f'expiring after {updated["strike_window"]} seconds.'
            )

    @security.command(name="logs", description="Show recent security events for this server.")
    @commands.guild_only()
    @staff_only("automod")
    async def logs(self, ctx: commands.Context, limit: int = 10):
        try:
            events = recent_security_events(self.bot.store, ctx.guild.id, limit=limit)
        except ValueError as exc:
            return await ctx.reply(f"❌ {exc}")
        await ctx.reply(embed=build_security_logs_embed(events))

    @security.command(name="test", description="Simulate a threshold decision without punishing anyone.")
    @commands.guild_only()
    @staff_only("automod")
    async def test(self, ctx: commands.Context):
        decision = simulate_security_policy(self._policy(ctx.guild.id))
        await ctx.reply(
            f"🧪 Simulation only — no Discord action was performed. "
            f'Decision at threshold: **{decision["action"]}** '
            f'({decision["reason"]}).'
        )


async def setup(bot):
    await bot.add_cog(Security(bot))
