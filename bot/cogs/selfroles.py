"""Opt-in member roles for language, project and notification interests."""
from __future__ import annotations

import logging

import discord
from discord.ext import commands

from bot.services.selfroles import is_assignable_role, normalize_role_ids

log = logging.getLogger(__name__)


class SelfRoles(commands.Cog, name="Self Roles"):
    def __init__(self, bot):
        self.bot = bot

    def _allowed_ids(self, guild_id: int) -> list[int]:
        settings = self.bot.settings(guild_id)
        settings["self_roles"] = normalize_role_ids(settings.get("self_roles", []))
        return settings["self_roles"]

    def _can_manage(self, role: discord.Role, guild: discord.Guild) -> bool:
        me = guild.me
        if me is None:
            return False
        return is_assignable_role(
            role.id,
            everyone_id=guild.default_role.id,
            managed=role.managed,
            role_position=role.position,
            bot_top_role_position=me.top_role.position,
        )

    @commands.group(name="selfroles", invoke_without_command=True,
                    description="Manage the server's opt-in role list.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_roles=True)
    async def selfroles(self, ctx: commands.Context):
        ids = self._allowed_ids(ctx.guild.id)
        roles = [ctx.guild.get_role(role_id) for role_id in ids]
        roles = [role for role in roles if role is not None]
        if not roles:
            return await ctx.reply("No self-assignable roles are configured. Use `!selfroles add @role`.")
        await ctx.reply("**Self-assignable roles**\n" + "\n".join(role.mention for role in roles))

    @selfroles.command(name="add", description="Allow members to assign a role to themselves.")
    @commands.has_guild_permissions(manage_roles=True)
    async def add_role(self, ctx: commands.Context, role: discord.Role):
        if not self._can_manage(role, ctx.guild):
            return await ctx.reply("❌ That role is managed by an integration, is @everyone, or is not below my highest role.")
        ids = self._allowed_ids(ctx.guild.id)
        if role.id in ids:
            return await ctx.reply(f"{role.mention} is already self-assignable.")
        ids.append(role.id)
        self.bot.store.save()
        await ctx.reply(f"✅ Members can now opt into {role.mention}. Only add roles you are comfortable letting members choose.")

    @selfroles.command(name="remove", description="Remove a role from the self-assignable list.")
    @commands.has_guild_permissions(manage_roles=True)
    async def remove_role(self, ctx: commands.Context, role: discord.Role):
        ids = self._allowed_ids(ctx.guild.id)
        if role.id not in ids:
            return await ctx.reply(f"{role.mention} is not in the self-assignable list.")
        ids.remove(role.id)
        self.bot.store.save()
        await ctx.reply(f"✅ {role.mention} can no longer be newly self-assigned. Existing members keep it until they remove it or staff change it.")

    @commands.hybrid_command(name="iam", description="Give yourself an approved opt-in role.")
    @commands.guild_only()
    async def iam(self, ctx: commands.Context, role: discord.Role):
        ids = self._allowed_ids(ctx.guild.id)
        if role.id not in ids:
            return await ctx.reply("❌ That role is not available for self-assignment.", ephemeral=ctx.interaction is not None)
        if not self._can_manage(role, ctx.guild):
            return await ctx.reply("❌ That role cannot currently be managed by me.", ephemeral=ctx.interaction is not None)
        if role in ctx.author.roles:
            return await ctx.reply(f"You already have {role.mention}.", ephemeral=ctx.interaction is not None)
        try:
            await ctx.author.add_roles(role, reason=f"Self-assigned by {ctx.author} ({ctx.author.id})")
        except discord.Forbidden:
            return await ctx.reply("❌ I cannot assign that role. Check my Manage Roles permission and role position.",
                                   ephemeral=ctx.interaction is not None)
        except discord.HTTPException:
            log.exception("Could not self-assign role %s in guild %s", role.id, ctx.guild.id)
            return await ctx.reply("❌ Discord could not assign that role. Please try again.",
                                   ephemeral=ctx.interaction is not None)
        await ctx.reply(f"✅ Added {role.mention}.", ephemeral=ctx.interaction is not None)

    @commands.hybrid_command(name="iamnot", description="Remove a role from yourself.")
    @commands.guild_only()
    async def iamnot(self, ctx: commands.Context, role: discord.Role):
        if not self._can_manage(role, ctx.guild):
            return await ctx.reply("❌ I cannot remove that role because of its integration or role hierarchy.",
                                   ephemeral=ctx.interaction is not None)
        if role not in ctx.author.roles:
            return await ctx.reply(f"You do not have {role.mention}.", ephemeral=ctx.interaction is not None)
        try:
            await ctx.author.remove_roles(role, reason=f"Self-removed by {ctx.author} ({ctx.author.id})")
        except discord.Forbidden:
            return await ctx.reply("❌ I cannot remove that role. Check my Manage Roles permission and role position.",
                                   ephemeral=ctx.interaction is not None)
        except discord.HTTPException:
            log.exception("Could not self-remove role %s in guild %s", role.id, ctx.guild.id)
            return await ctx.reply("❌ Discord could not remove that role. Please try again.",
                                   ephemeral=ctx.interaction is not None)
        await ctx.reply(f"✅ Removed {role.mention}.", ephemeral=ctx.interaction is not None)


async def setup(bot):
    await bot.add_cog(SelfRoles(bot))
