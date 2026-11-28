"""Manage category-specific staff role access while retaining legacy defaults."""
from __future__ import annotations

import discord
from discord.ext import commands

from bot.services.staff_permissions import STAFF_PERMISSION_CATEGORIES


class StaffPermissions(commands.Cog, name="Staff Permissions"):
    def __init__(self, bot):
        self.bot = bot

    @staticmethod
    def _category(value: str) -> str | None:
        category = value.strip().lower()
        return category if category in STAFF_PERMISSION_CATEGORIES else None

    @commands.group(
        name="staffperm",
        invoke_without_command=True,
        description="View category-specific staff role permissions.",
    )
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def staffperm(self, ctx: commands.Context):
        configured = self.bot.settings(ctx.guild.id)["staff_permissions"]
        lines = []
        for category in STAFF_PERMISSION_CATEGORIES:
            role_ids = configured.get(category)
            if role_ids is None:
                description = "uses the existing Staff role"
            elif not role_ids:
                description = "admins, server owner and configured bot owner only"
            else:
                description = ", ".join(f"<@&{role_id}>" for role_id in role_ids)
            lines.append(f"**{category.title()}** — {description}")
        await ctx.reply("**Staff permission categories**\n" + "\n".join(lines))

    @staffperm.command(name="set", description="Replace a category's allowed staff roles.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def set_permission(self, ctx: commands.Context, category: str, role: discord.Role):
        category = self._category(category)
        if category is None:
            return await ctx.reply(
                "❌ Choose one of: " + ", ".join(STAFF_PERMISSION_CATEGORIES)
            )
        if role.is_default():
            return await ctx.reply("❌ @everyone cannot be a staff permission role.")
        settings = self.bot.settings(ctx.guild.id)
        settings["staff_permissions"][category] = [role.id]
        self.bot.store.save()
        await ctx.reply(
            f"✅ {category.title()} access is now limited to {role.mention}, "
            "server administrators, the server owner and configured bot owners. The legacy Staff role "
            "no longer grants this category unless it is added."
        )

    @staffperm.command(name="add", description="Add a role to a category's allowed staff roles.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def add_permission(self, ctx: commands.Context, category: str, role: discord.Role):
        category = self._category(category)
        if category is None:
            return await ctx.reply(
                "❌ Choose one of: " + ", ".join(STAFF_PERMISSION_CATEGORIES)
            )
        if role.is_default():
            return await ctx.reply("❌ @everyone cannot be a staff permission role.")
        settings = self.bot.settings(ctx.guild.id)
        roles = settings["staff_permissions"].get(category)
        if roles is None:
            # Adding to an unconfigured category should not unexpectedly
            # revoke the existing Staff role's access.
            legacy_staff_role = settings.get("staff_role")
            roles = [legacy_staff_role] if legacy_staff_role else []
            settings["staff_permissions"][category] = roles
        if role.id in roles:
            return await ctx.reply(f"{role.mention} already has {category} access.")
        roles.append(role.id)
        self.bot.store.save()
        await ctx.reply(f"✅ Added {role.mention} to {category} access.")

    @staffperm.command(name="remove", description="Remove a role from a category's allowed staff roles.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def remove_permission(self, ctx: commands.Context, category: str, role: discord.Role):
        category = self._category(category)
        if category is None:
            return await ctx.reply(
                "❌ Choose one of: " + ", ".join(STAFF_PERMISSION_CATEGORIES)
            )
        settings = self.bot.settings(ctx.guild.id)
        roles = settings["staff_permissions"].get(category)
        if roles is None or role.id not in roles:
            return await ctx.reply(f"{role.mention} is not configured for {category}.")
        roles.remove(role.id)
        self.bot.store.save()
        await ctx.reply(
            f"✅ Removed {role.mention} from {category} access. "
            "An empty list means only administrators, the server owner and configured bot owners retain access."
        )

    @staffperm.command(name="reset", description="Restore the legacy Staff role for a category.")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def reset_permission(self, ctx: commands.Context, category: str):
        category = self._category(category)
        if category is None:
            return await ctx.reply(
                "❌ Choose one of: " + ", ".join(STAFF_PERMISSION_CATEGORIES)
            )
        self.bot.settings(ctx.guild.id)["staff_permissions"].pop(category, None)
        self.bot.store.save()
        await ctx.reply(
            f"✅ {category.title()} access now uses the existing Staff role again."
        )


async def setup(bot):
    await bot.add_cog(StaffPermissions(bot))
