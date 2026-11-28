"""One friendly error handler for prefix commands AND slash commands."""
from __future__ import annotations

import contextlib
import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from bot.config import PREFIX, SETUP_PREFIX
from bot.utils.checks import NotBotOwner, NotStaff

log = logging.getLogger(__name__)


def unwrap(error: BaseException) -> BaseException:
    """Dig through CommandInvokeError / HybridCommandError wrappers to the real exception."""
    for _ in range(5):
        inner = getattr(error, "original", None)
        if inner is None or inner is error:
            break
        error = inner
    return error


def describe(error: BaseException, name: str) -> Optional[str]:
    """Friendly text for an expected error, or None when it is an unexpected bug."""
    error = unwrap(error)
    if isinstance(error, (NotStaff, NotBotOwner)):
        return str(error)
    if isinstance(error, (commands.NoPrivateMessage, app_commands.NoPrivateMessage)):
        return "This command only works inside a server."
    if isinstance(error, (commands.BotMissingPermissions, app_commands.BotMissingPermissions)):
        return "I'm missing permissions: " + ", ".join(f"`{p}`" for p in error.missing_permissions)
    if isinstance(error, (commands.MissingPermissions, app_commands.MissingPermissions)):
        return "You're missing permissions: " + ", ".join(f"`{p}`" for p in error.missing_permissions)
    if isinstance(error, (commands.CommandOnCooldown, app_commands.CommandOnCooldown)):
        return f"Slow down - try again in {error.retry_after:.0f}s."
    if isinstance(error, (commands.CheckFailure, app_commands.CheckFailure)):
        return "You can't use this command here."
    if isinstance(error, commands.MissingRequiredArgument):
        return f"Missing `{error.param.name}`. See `{PREFIX}help {name}`."
    if isinstance(error, commands.BadArgument):
        return f"Invalid argument. See `{PREFIX}help {name}`."
    if isinstance(error, commands.UserInputError):
        return f"Check your input. See `{PREFIX}help {name}`."
    if isinstance(error, discord.Forbidden):
        return "I don't have permission to do that."
    return None


class Errors(commands.Cog, name="Errors"):
    def __init__(self, bot):
        self.bot = bot
        self._old_tree_error = bot.tree.on_error
        bot.tree.on_error = self.on_app_error

    def cog_unload(self):
        self.bot.tree.on_error = self._old_tree_error

    async def on_app_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        name = interaction.command.qualified_name if interaction.command else "help"
        msg = describe(error, name)
        if msg is None:
            log.error("slash command error in /%s", name, exc_info=unwrap(error))
            msg = "Something went wrong."
        with contextlib.suppress(discord.HTTPException):
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)

    @commands.Cog.listener()
    async def on_command_error(self, ctx: commands.Context, error: Exception):
        if isinstance(error, commands.CommandNotFound):
            return
        cmd = ctx.command.name if ctx.command else None
        if ctx.prefix == SETUP_PREFIX and cmd != "setup":
            return      # `$` only belongs to the setup command; stay silent for things like "$5"
        if cmd == "setup" and ctx.prefix != SETUP_PREFIX and type(unwrap(error)) is commands.CheckFailure:
            msg = f"Use `{SETUP_PREFIX}setup` for that command."
        else:
            msg = describe(error, ctx.command.qualified_name if ctx.command else "help")
        if msg is None:
            log.error("command error in %s", cmd, exc_info=unwrap(error))
            msg = "Something went wrong."
        with contextlib.suppress(discord.HTTPException):
            await ctx.reply(msg, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Errors(bot))
