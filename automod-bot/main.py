"""Automod-only Discord bot entry point."""
from __future__ import annotations
import asyncio
import logging
import discord
from discord import app_commands
from discord.ext import commands
from config import BOT_NAME,DATABASE_PATH,OWNER_ID,PREFIX,TOKEN
from core.heat import HeatTracker
from core.punish import Punisher
from database import Database
from ui.setup_view import SetupView
from ui.settings_view import SettingsView
from ui.modals import ConfirmResetView
from cogs.blword import WordResetView
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log=logging.getLogger("automod")
class AutomodBot(commands.Bot):
    def __init__(self):
        intents=discord.Intents.default()
        intents.guilds=True
        intents.messages=True
        intents.message_content=True
        super().__init__(command_prefix=commands.when_mentioned_or(PREFIX),intents=intents,owner_id=OWNER_ID or None,help_command=None)
        self.db=Database(DATABASE_PATH)
        self.heat=HeatTracker()
        self.punisher=Punisher()
        self.logger=log
    async def setup_hook(self):
        await self.db.initialize()
        for extension in ("cogs.automod","cogs.blword","cogs.help"):
            await self.load_extension(extension)
        self.add_view(SetupView(self))
        self.add_view(SettingsView(self))
        self.add_view(ConfirmResetView(self))
        self.add_view(WordResetView(self))
        try:
            synced=await self.tree.sync()
            log.info("Synced %d application commands",len(synced))
        except (discord.HTTPException,app_commands.CommandSyncFailure):
            log.exception("Slash command synchronization failed")
    async def close(self):
        await self.db.close()
        await super().close()
    async def on_ready(self):
        log.info("%s connected as %s",BOT_NAME,self.user)
    async def on_command_error(self,ctx,error):
        error=getattr(error,"original",error)
        if isinstance(error,commands.CommandNotFound):
            return
        if isinstance(error,commands.MissingPermissions):
            message="You need the Manage Server permission or Administrator."
        elif isinstance(error,commands.NoPrivateMessage):
            message="This command can only be used in a server."
        elif isinstance(error,commands.MissingRequiredArgument):
            message=f"Missing argument: {error.param.name}."
        elif isinstance(error,commands.BadArgument):
            message="One of the command arguments is invalid."
        else:
            log.error("Command failed",exc_info=(type(error),error,error.__traceback__))
            message="The command failed unexpectedly. The error has been logged."
        try:
            if ctx.interaction and not ctx.interaction.response.is_done():
                await ctx.send(message,ephemeral=True)
            else:
                await ctx.send(message,delete_after=8)
        except discord.HTTPException:
            pass
    async def on_tree_error(self,interaction,error):
        if isinstance(error,app_commands.MissingPermissions):
            message="You need the Manage Server permission or Administrator."
        elif isinstance(error,app_commands.CheckFailure):
            message="This command is not available to you here."
        else:
            log.error("Application command failed",exc_info=(type(error),error,error.__traceback__))
            message="The command failed unexpectedly."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(message,ephemeral=True)
            else:
                await interaction.response.send_message(message,ephemeral=True)
        except discord.HTTPException:
            pass
async def run():
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN is missing. Copy .env.example to .env and configure it.")
    bot=AutomodBot()
    bot.tree.on_error=bot.on_tree_error
    try:
        await bot.start(TOKEN)
    finally:
        await bot.close()
if __name__=="__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        log.info("Shutdown requested.")
