"""Bot-owner tools (prefix commands only, hidden from everyone else) + optional scheduled shutdown reminder."""
from __future__ import annotations

import asyncio
import contextlib
import logging

import discord
from discord.ext import commands

from bot.config import HOSTING_URL, ORANGE, OWNER_IDS, SHUTDOWN_AFTER_HOURS
from bot.utils.checks import owner_only
from bot.utils.helpers import E

log = logging.getLogger(__name__)


class Owner(commands.Cog, name="Owner"):
    def __init__(self, bot):
        self.bot = bot
        self.task: asyncio.Task | None = None

    async def cog_load(self):
        if SHUTDOWN_AFTER_HOURS > 0:
            self.task = asyncio.create_task(self._scheduled_shutdown())

    def cog_unload(self):
        if self.task:
            self.task.cancel()

    async def _scheduled_shutdown(self):
        """From the old app.py: after N hours DM the owner a restart reminder and shut the bot down."""
        await self.bot.wait_until_ready()
        log.info("Scheduled shutdown in %s hours", SHUTDOWN_AFTER_HOURS)
        await asyncio.sleep(SHUTDOWN_AFTER_HOURS * 3600)
        desc = f"The bot has been up for {SHUTDOWN_AFTER_HOURS} hours and is shutting down now.\n**Don't forget to restart it!**"
        if HOSTING_URL:
            desc += f"\n\n[Open your hosting dashboard]({HOSTING_URL})"
        for oid in list(OWNER_IDS):
            with contextlib.suppress(discord.HTTPException):
                owner = await self.bot.fetch_user(oid)
                await owner.send(embed=E("⚠️ Bot restart reminder", desc, color=ORANGE))
        await self.bot.close()

    @commands.command(name="health", hidden=True, description="Show bot runtime and storage health")
    @owner_only()
    async def health(self, ctx):
        snapshot = self.bot.health_snapshot()
        storage = snapshot["storage"]
        collections = storage.get("collections", {})
        collection_text = ", ".join(
            f"{name}: {count}" for name, count in sorted(collections.items())
        ) or "No collection data"
        embed = E(
            "Bot health",
            f"**Status:** {snapshot['status']}\n"
            f"**Gateway ready:** {snapshot['gateway_ready']}\n"
            f"**Uptime:** {snapshot['uptime_seconds']} seconds\n"
            f"**Guilds cached:** {snapshot['guild_count']}\n"
            f"**Shards:** {snapshot['active_shards']} active / {snapshot['shard_count']} configured\n"
            f"**Latency:** {snapshot['latency_ms'] if snapshot['latency_ms'] is not None else 'unavailable'} ms\n"
            f"**Storage:** {storage.get('backend', 'unknown')} ({snapshot['storage_status']})\n"
            f"**Storage size:** {storage.get('size_bytes', 0)} bytes\n"
            f"**Collections:** {collection_text}",
        )
        await ctx.reply(embed=embed, ephemeral=True)

    @commands.command(hidden=True, description="Load a cog, e.g. !load giveaway")
    @owner_only()
    async def load(self, ctx, name: str):
        await self.bot.load_extension(f"bot.cogs.{name}")
        await ctx.reply(f"✅ Loaded `{name}`. Run `{ctx.prefix}sync` if it has slash commands.")

    @commands.command(hidden=True, description="Unload a cog")
    @owner_only()
    async def unload(self, ctx, name: str):
        if name in ("owner", "errors"):
            return await ctx.reply("I won't unload that one.")
        await self.bot.unload_extension(f"bot.cogs.{name}")
        await ctx.reply(f"✅ Unloaded `{name}`.")

    @commands.command(hidden=True, description="Reload a cog after editing its file")
    @owner_only()
    async def reload(self, ctx, name: str):
        await self.bot.reload_extension(f"bot.cogs.{name}")
        await ctx.reply(f"✅ Reloaded `{name}`.")

    @commands.command(hidden=True, description="Re-sync slash commands with Discord")
    @owner_only()
    async def sync(self, ctx):
        synced = await self.bot.tree.sync()
        await ctx.reply(f"✅ Synced {len(synced)} slash commands.")

    @commands.command(hidden=True, description="Shut the bot down")
    @owner_only()
    async def shutdown(self, ctx):
        await ctx.reply("👋 Shutting down.")
        await self.bot.close()


async def setup(bot):
    await bot.add_cog(Owner(bot))
