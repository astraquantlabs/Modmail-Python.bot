"""The bot class: loads every file in bot/cogs automatically."""
from __future__ import annotations

import asyncio
import logging
import math
import os
import time
from pathlib import Path
from typing import Optional

import aiohttp
import discord
from discord.ext import commands

from bot.config import (BOT_NAME, DATA_FILE, DISABLED_COGS, OWNER_IDS, PREFIX, SETUP_PREFIX,
                        SHARDING_ENABLED, SQLITE_FILE, STORAGE_BACKEND, build_execution_provider)
from bot.store import Store
from bot.sqlite_store import SQLiteStore
from bot.services.staff_permissions import role_has_permission
from bot.utils.helpers import dm

log = logging.getLogger("pydis")


def build_presence_text(prefix: str) -> str:
    """Return the public Discord activity text for this project."""
    return f"{BOT_NAME} • {prefix}help"


def get_prefix(bot, message):
    if message.content.startswith(SETUP_PREFIX):
        return SETUP_PREFIX
    return commands.when_mentioned_or(PREFIX)(bot, message)


class PyBot(commands.AutoShardedBot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True            # privileged: enable "Server Members Intent" in the Developer Portal
        intents.message_content = True    # privileged: enable "Message Content Intent" in the Developer Portal
        super().__init__(
            command_prefix=get_prefix,
            intents=intents,
            help_command=None,
            allowed_mentions=discord.AllowedMentions.none(),
            shard_count=None if SHARDING_ENABLED else 1,
        )
        if STORAGE_BACKEND == "json":
            self.store = Store(DATA_FILE)
        elif STORAGE_BACKEND == "sqlite":
            self.store = SQLiteStore(SQLITE_FILE, legacy_path=DATA_FILE)
        else:
            raise ValueError("STORAGE_BACKEND must be either 'json' or 'sqlite'")
        self.session: Optional[aiohttp.ClientSession] = None
        self.started_at = time.time()
        self.dashboard_server = None
        self.dashboard_task = None
        self.dashboard_agent_task = None
        self.suppressed_deletes: set[int] = set()   # message ids automod removed (so the message log skips them)
        self.add_check(self._prefix_gate)

    # ---- helpers used by every cog ---------------------------------------------------------
    @staticmethod
    async def _prefix_gate(ctx: commands.Context) -> bool:
        """`$` works ONLY for the setup command, and the setup command works ONLY with `$`."""
        return (ctx.prefix == SETUP_PREFIX) == (ctx.command is not None and ctx.command.name == "setup")

    def settings(self, guild_id: int) -> dict:
        return self.store.guild(guild_id)

    def is_staff(self, m) -> bool:
        if not isinstance(m, discord.Member):
            return False
        rid = self.settings(m.guild.id)["staff_role"]
        return (m.id in OWNER_IDS or m.id == m.guild.owner_id or m.guild_permissions.administrator
                or (rid is not None and any(r.id == rid for r in m.roles)))

    def has_staff_permission(self, m, category: str) -> bool:
        """Check a category override, falling back to the legacy staff role.

        Server owners, administrators and configured bot owners always retain
        access. An explicitly configured empty role list denies ordinary staff.
        """
        if not isinstance(m, discord.Member):
            return False
        if m.id in OWNER_IDS or m.id == m.guild.owner_id or m.guild_permissions.administrator:
            return True
        allowed_roles = self.settings(m.guild.id)["staff_permissions"].get(category)
        if allowed_roles is None:
            return self.is_staff(m)
        return role_has_permission((role.id for role in m.roles), allowed_roles)

    def is_exempt(self, m) -> bool:
        """Staff and the optional 'trusted' role skip automod."""
        if self.is_staff(m):
            return True
        tid = self.settings(m.guild.id)["trusted_role"]
        return tid is not None and any(r.id == tid for r in m.roles)

    async def log_to(self, guild: discord.Guild, key: str, embed: discord.Embed = None, **kw) -> bool:
        """Send to a configured log channel ('mod_log', 'msg_log', 'mm_log')."""
        cid = self.settings(guild.id).get(key)
        ch = guild.get_channel(cid) if cid else None
        if ch is None:
            return False
        try:
            await ch.send(embed=embed, **kw)
            return True
        except discord.HTTPException as exc:
            retry_after = getattr(exc, "retry_after", None)
            log.warning(
                "Discord API request failed while sending configured log channel "
                "(guild_id=%s channel_id=%s status=%s retry_after=%s)",
                guild.id, cid, getattr(exc, "status", "unknown"),
                retry_after if retry_after is not None else "unknown",
            )
            return False

    async def notify_owner(self, text: str) -> None:
        for oid in list(OWNER_IDS):
            try:
                u = self.get_user(oid) or await self.fetch_user(oid)
            except discord.HTTPException:
                continue
            await dm(u, text)

    # ---- lifecycle -------------------------------------------------------------------------
    async def _start_integrated_dashboard(self) -> None:
        """Start the optional dashboard API in this bot process when configured."""
        enabled = os.getenv("DASHBOARD_ENABLED", "false").strip().lower()
        if enabled not in {"1", "true", "yes", "on"}:
            return
        if os.getenv("DASHBOARD_MODE", "integrated").strip().lower() == "standalone":
            return

        from dashboard.backend.app.config import DashboardSettings

        settings = DashboardSettings.from_env()
        if not settings.enabled or settings.mode != "integrated":
            return

        try:
            import uvicorn
            from dashboard.backend.app.main import create_app
        except ImportError as exc:
            raise RuntimeError(
                "Integrated dashboard dependencies are missing. Install dashboard/backend/requirements.txt before enabling the dashboard."
            ) from exc

        application = create_app(settings, bot_runtime=self)
        configuration = uvicorn.Config(
            application,
            host=settings.host,
            port=settings.port,
            log_level="warning",
            access_log=False,
        )

        class EmbeddedDashboardServer(uvicorn.Server):
            def install_signal_handlers(self) -> None:
                # discord.py owns process signals; Uvicorn must not replace them.
                return

        self.dashboard_server = EmbeddedDashboardServer(configuration)
        self.dashboard_task = asyncio.create_task(
            self.dashboard_server.serve(), name="programming-bot-dashboard"
        )

        def report_dashboard_failure(task: asyncio.Task) -> None:
            if task.cancelled():
                return
            error = task.exception()
            if error is not None:
                log.error("Dashboard API stopped unexpectedly: %s", error)

        self.dashboard_task.add_done_callback(report_dashboard_failure)

    async def _handle_dashboard_command(self, command: dict) -> dict:
        """Execute the dashboard's narrow allowlisted RPC contract inside this bot."""
        if not isinstance(command, dict):
            raise ValueError("Dashboard command must be an object.")
        action = command.get("type")
        if action == "health_snapshot":
            return self.health_snapshot()

        guild_id = command.get("guild_id")
        if not isinstance(guild_id, str) or not guild_id.isdecimal():
            raise ValueError("Dashboard command has an invalid server ID.")
        guild = self.get_guild(int(guild_id))
        if guild is None:
            raise ValueError("The bot is not currently in this server.")

        if action == "get_guild_settings":
            settings = self.settings(int(guild_id))
            allowed = {
                "staff_role", "trusted_role", "mod_log", "msg_log", "mm_category",
                "mm_log", "welcome_channel", "welcome_text", "automod", "link_allow",
                "words", "starboard_channel", "starboard_emoji", "starboard_threshold",
                "suggestion_channel", "self_roles", "staff_permissions", "security",
                "programming",
            }
            return {key: settings[key] for key in allowed if key in settings}

        if action == "update_automod":
            from dashboard.backend.app.configuration import (
                apply_automod_update,
                validate_automod_update,
            )
            changes = validate_automod_update({"automod": command.get("changes")})
            actor_id = command.get("actor_id")
            if not isinstance(actor_id, str) or not actor_id.isdecimal():
                raise ValueError("Dashboard audit actor is invalid.")
            updated = apply_automod_update(
                self.store, int(guild_id), actor_id, changes
            )
            return {"automod": updated}

        if action == "get_configuration_history":
            from dashboard.backend.app.configuration import get_configuration_history
            return {
                "events": get_configuration_history(self.store, int(guild_id))
            }

        raise ValueError("Unsupported dashboard command.")

    async def _start_dashboard_agent(self) -> None:
        """Connect this bot process to a separately hosted dashboard when configured."""
        dashboard_url = os.getenv("DASHBOARD_AGENT_URL", "").strip()
        installation_id = os.getenv("DASHBOARD_INSTALLATION_ID", "").strip()
        agent_token = os.getenv("DASHBOARD_AGENT_TOKEN", "")
        configured = (dashboard_url, installation_id, agent_token)
        if not any(configured):
            return
        if not all(configured):
            log.warning(
                "dashboard agent settings are incomplete; set DASHBOARD_AGENT_URL, "
                "DASHBOARD_INSTALLATION_ID and DASHBOARD_AGENT_TOKEN together"
            )
            return
        try:
            from dashboard.backend.app.agent_client import run_agent_forever
        except ImportError:
            log.warning(
                "dashboard agent dependency is unavailable; install "
                "dashboard/backend/requirements.txt to enable remote dashboard connectivity"
            )
            return
        self.dashboard_agent_task = asyncio.create_task(
            run_agent_forever(
                dashboard_url,
                installation_id,
                agent_token,
                guild_ids_provider=lambda: [str(guild.id) for guild in self.guilds],
                command_handler=self._handle_dashboard_command,
            ),
            name="programming-bot-dashboard-agent",
        )
        log.info("outbound dashboard agent started for installation %s", installation_id)

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        await self._start_integrated_dashboard()
        self.execution_provider, self.execution_provider_status = build_execution_provider(self.session)
        if self.execution_provider_status not in {"disabled", "ready"}:
            log.warning("code execution provider is not ready (status=%s)", self.execution_provider_status)
        elif self.execution_provider_status == "ready":
            log.info("code execution provider configured (type=%s)", type(self.execution_provider).__name__)
        if not OWNER_IDS:
            log.warning("OWNER_ID is not set in .env - only the server owner can use $setup")
        for path in sorted((Path(__file__).parent / "cogs").glob("*.py")):
            name = path.stem
            if name.startswith("_") or name in DISABLED_COGS:
                continue
            try:
                await self.load_extension(f"bot.cogs.{name}")
                log.info("loaded cog: %s", name)
            except Exception:
                log.exception("failed to load cog: %s", name)
        try:
            await self.tree.sync()
        except Exception:
            log.exception("slash command sync failed")
        await self._start_dashboard_agent()

    async def close(self):
        if self.dashboard_agent_task is not None and not self.dashboard_agent_task.done():
            self.dashboard_agent_task.cancel()
            await asyncio.gather(self.dashboard_agent_task, return_exceptions=True)
        if self.dashboard_server is not None:
            self.dashboard_server.should_exit = True
            if self.dashboard_task is not None and not self.dashboard_task.done():
                try:
                    await asyncio.wait_for(self.dashboard_task, timeout=10)
                except asyncio.TimeoutError:
                    self.dashboard_task.cancel()
                    await asyncio.gather(self.dashboard_task, return_exceptions=True)
        try:
            # Stop the gateway client and unload cogs before closing shared HTTP/storage resources.
            await super().close()
        finally:
            try:
                if self.session and not self.session.closed:
                    await self.session.close()
            finally:
                close_store = getattr(self.store, "close", None)
                if close_store is not None:
                    close_store()

    def health_snapshot(self) -> dict:
        """Return an owner-safe health snapshot without filesystem paths or secrets."""
        runtime = self.runtime_stats()
        try:
            raw_storage = self.store.stats()
            storage = {
                "backend": raw_storage.get("backend", "unknown"),
                "size_bytes": raw_storage.get("size_bytes", 0),
                "guilds": raw_storage.get("guilds", 0),
                "collections": raw_storage.get("collections", {}),
            }
            storage_status = "ok"
        except Exception:
            log.exception("storage health diagnostics failed")
            storage = {"backend": STORAGE_BACKEND, "status": "unavailable"}
            storage_status = "degraded"
        return {
            "status": "degraded" if storage_status != "ok" else ("ready" if self.is_ready() else "starting"),
            "gateway_ready": self.is_ready(),
            "storage_status": storage_status,
            **runtime,
            "storage": storage,
        }

    def runtime_stats(self) -> dict:
        """Return non-sensitive runtime and shard diagnostics for operators."""
        latency = self.latency
        shards = getattr(self, "shards", {}) or {}
        return {
            "shard_count": self.shard_count,
            "active_shards": len(shards),
            "shard_ids": sorted(shards),
            "guild_count": len(self.guilds),
            "latency_ms": round(latency * 1000, 1) if math.isfinite(latency) else None,
            "uptime_seconds": max(0, int(time.time() - self.started_at)),
        }

    async def on_error(self, event_method: str, *args, **kwargs):
        """Log uncaught gateway event failures with the event name."""
        log.exception("Unhandled Discord event (event=%s)", event_method)

    async def on_shard_ready(self, shard_id: int):
        log.info("Shard %s is ready", shard_id)

    async def on_shard_disconnect(self, shard_id: int):
        log.warning("Shard %s disconnected", shard_id)

    async def on_shard_resumed(self, shard_id: int):
        log.info("Shard %s resumed its gateway session", shard_id)

    async def on_ready(self):
        log.info("Logged in as %s (%s); runtime=%s", self.user, self.user.id, self.runtime_stats())
        await self.change_presence(activity=discord.Game(name=build_presence_text(PREFIX)))

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return
        if message.guild is None:      # DMs belong to the modmail cog (it listens to on_message itself)
            return
        # Automod runs first; if it removed the message we don't run commands for it.
        if message.guild and isinstance(message.author, discord.Member) and not self.is_exempt(message.author):
            automod = self.get_cog("AutoMod")
            if automod is not None:
                try:
                    if await automod.check(message):
                        return
                except Exception:
                    log.exception("automod crashed on a message (message is let through)")
        await self.process_commands(message)
