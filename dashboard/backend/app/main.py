"""FastAPI application factory for the optional Programming Bot dashboard."""
from __future__ import annotations

from collections.abc import Callable
import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlencode

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from .config import DashboardSettings
from .configuration import (ConfigurationUpdateError, apply_automod_update, get_configuration_history, validate_automod_update)
from .security.csrf import verify_csrf_token
from .security.oauth import SQLiteOAuthStateStore
from .security.rbac import is_global_owner, role_allows
from .security.sessions import SQLiteSessionStore
from .agent_gateway import request_agent, router as agent_gateway_router
from .installations import SQLiteInstallationRegistry
from .replay_store import SQLiteNonceStore

DISCORD_AUTHORIZE_URL = "https://discord.com/oauth2/authorize"
DISCORD_TOKEN_URL = "https://discord.com/api/oauth2/token"
DISCORD_USER_URL = "https://discord.com/api/users/@me"
DISCORD_GUILDS_URL = "https://discord.com/api/users/@me/guilds"
DISCORD_GUILD_URL = "https://discord.com/api/v10/guilds"
GUILD_SETTINGS_PUBLIC_FIELDS = (
    "staff_role", "trusted_role", "mod_log", "msg_log", "mm_category", "mm_log",
    "welcome_channel", "welcome_text", "automod", "link_allow", "words",
    "starboard_channel", "starboard_emoji", "starboard_threshold",
    "suggestion_channel", "self_roles", "staff_permissions", "security", "programming",
)
MANAGE_GUILD_PERMISSION = 1 << 5
ADMINISTRATOR_PERMISSION = 1 << 3


def _session_from_request(request: Request):
    """Return the current server-side session or reject the request."""
    session_id = request.cookies.get("dashboard_session")
    session = request.app.state.sessions.get(session_id)
    if session is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return session


def _can_manage_guild(guild: dict) -> bool:
    """Only return guilds the authenticated Discord user can administer."""
    if guild.get("owner") is True:
        return True
    try:
        permissions = int(guild.get("permissions", "0"))
    except (TypeError, ValueError):
        return False
    return bool(permissions & (MANAGE_GUILD_PERMISSION | ADMINISTRATOR_PERMISSION))


def create_app(
    settings: DashboardSettings | Callable[[], DashboardSettings] | None = None,
    *,
    bot_runtime: object | None = None,
) -> FastAPI:
    """Create the dashboard API, optionally connected to an in-process bot runtime."""
    if settings is None:
        configured = DashboardSettings.from_env()
    else:
        configured = settings() if callable(settings) else settings
    if not configured.enabled:
        raise RuntimeError("Dashboard is disabled. Set DASHBOARD_ENABLED=true to enable it.")

    app = FastAPI(title="Programming Bot Dashboard API", version="1.0.0")
    app.state.settings = configured
    app.state.started_at = monotonic()
    app.state.bot_runtime = bot_runtime
    data_dir = Path(os.environ.get("DASHBOARD_DATA_DIR", "data/dashboard"))
    data_dir.mkdir(parents=True, exist_ok=True)
    app.state.agent_connections = {}
    app.state.agent_last_seen = {}
    app.include_router(agent_gateway_router)
    if configured.database_url:
        from .postgres_store import (
            PostgresInstallationRegistry,
            PostgresNonceStore,
            PostgresOAuthStateStore,
            PostgresSessionStore,
        )

        app.state.storage_backend = "postgresql"
        app.state.installations = PostgresInstallationRegistry(
            configured.database_url, table_prefix=configured.database_table_prefix
        )
        app.state.agent_nonces = PostgresNonceStore(
            configured.database_url, table_prefix=configured.database_table_prefix
        )
        app.state.oauth_states = PostgresOAuthStateStore(
            configured.database_url, table_prefix=configured.database_table_prefix
        )
        app.state.sessions = PostgresSessionStore(
            configured.database_url,
            session_secret=configured.session_secret,
            csrf_secret=configured.csrf_secret,
            table_prefix=configured.database_table_prefix,
        )
    else:
        app.state.storage_backend = "sqlite"
        app.state.installations = SQLiteInstallationRegistry(data_dir / "installations.sqlite3")
        app.state.agent_nonces = SQLiteNonceStore(data_dir / "agent-nonces.sqlite3")
        app.state.oauth_states = SQLiteOAuthStateStore(data_dir / "oauth-states.sqlite3")
        app.state.sessions = SQLiteSessionStore(
            data_dir / "sessions.sqlite3",
            session_secret=configured.session_secret,
            csrf_secret=configured.csrf_secret,
        )

    @app.get("/api/v1/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/overview")
    async def overview(request: Request) -> dict[str, object]:
        """Return measured API health and owner-authorized bot diagnostics."""
        session = _session_from_request(request)
        bot_status: dict[str, object] = {
            "status": "not_connected",
            "metrics_available": False,
        }
        runtime = app.state.bot_runtime
        if runtime is None:
            owned_installations = app.state.installations.list_owned(
                owner_user_id=session.user_id
            )
            connected_count = sum(
                item["installation_id"] in app.state.agent_connections
                for item in owned_installations
            )
            bot_status = {
                "status": "agent_connected" if connected_count else "not_connected",
                "metrics_available": False,
                "connected_installations": connected_count,
                "installation_count": len(owned_installations),
            }
        elif not is_global_owner(session.user_id, configured.owner_id):
            bot_status = {"status": "restricted", "metrics_available": False}
        else:
            try:
                snapshot = runtime.health_snapshot()
                if not isinstance(snapshot, dict):
                    raise ValueError("Invalid bot health snapshot.")
                storage = snapshot.get("storage")
                if not isinstance(storage, dict):
                    storage = {}
                bot_status = {
                    "status": snapshot.get("status", "unknown"),
                    "gateway_ready": bool(snapshot.get("gateway_ready", False)),
                    "storage_status": snapshot.get("storage_status", "unknown"),
                    "shard_count": snapshot.get("shard_count"),
                    "active_shards": snapshot.get("active_shards"),
                    "guild_count": snapshot.get("guild_count"),
                    "latency_ms": snapshot.get("latency_ms"),
                    "uptime_seconds": snapshot.get("uptime_seconds"),
                    "storage_backend": storage.get("backend"),
                    "metrics_available": True,
                }
            except Exception:
                bot_status = {"status": "unavailable", "metrics_available": False}
        return {
            "api": {
                "status": "ready",
                "uptime_seconds": max(0, int(monotonic() - app.state.started_at)),
            },
            "bot": bot_status,
        }
    @app.get("/api/v1/me")
    async def current_user(request: Request) -> dict[str, str | bool | None]:
        session = _session_from_request(request)
        return {
            "id": session.user_id,
            "username": session.username,
            "avatar": session.avatar,
            "csrf_token": session.csrf_token,
            "is_bot_owner": is_global_owner(session.user_id, configured.owner_id),
        }

    @app.get("/api/v1/guilds")
    async def manageable_guilds(request: Request) -> list[dict[str, str | bool | None]]:
        session = _session_from_request(request)
        if not session.access_token:
            raise HTTPException(status_code=401, detail="Discord authorization is required.")
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    DISCORD_GUILDS_URL,
                    headers={"Authorization": f"Bearer {session.access_token}"},
                )
                response.raise_for_status()
                guilds = response.json()
            if not isinstance(guilds, list):
                raise ValueError("Discord returned an invalid guild list.")
        except (httpx.HTTPError, ValueError):
            raise HTTPException(
                status_code=502,
                detail="Discord server list could not be loaded. Please try again.",
            ) from None
        return [
            {
                "id": guild["id"],
                "name": guild["name"],
                "icon": guild.get("icon"),
                "owner": bool(guild.get("owner")),
            }
            for guild in guilds
            if isinstance(guild, dict)
            and isinstance(guild.get("id"), str)
            and isinstance(guild.get("name"), str)
            and _can_manage_guild(guild)
        ]

    @app.get("/api/v1/guilds/{guild_id}")
    async def guild_detail(guild_id: str, request: Request) -> dict[str, str | bool | None]:
        """Recheck the caller's Discord permissions before returning guild details."""
        session = _session_from_request(request)
        if not session.access_token:
            raise HTTPException(status_code=401, detail="Discord authorization is required.")
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    DISCORD_GUILDS_URL,
                    headers={"Authorization": f"Bearer {session.access_token}"},
                )
                response.raise_for_status()
                guilds = response.json()
            if not isinstance(guilds, list):
                raise ValueError("Discord returned an invalid guild list.")
        except (httpx.HTTPError, ValueError):
            raise HTTPException(
                status_code=502,
                detail="Discord server permissions could not be checked. Please try again.",
            ) from None

        guild = next(
            (
                item
                for item in guilds
                if isinstance(item, dict)
                and item.get("id") == guild_id
                and isinstance(item.get("name"), str)
                and _can_manage_guild(item)
            ),
            None,
        )
        if guild is None:
            # Do not reveal whether an inaccessible guild exists.
            raise HTTPException(status_code=404, detail="Server not found or access denied.")
        # Discord's live Manage Server, Administrator or owner grant maps to
        # the dashboard's server-administrator role for this request only.
        # No role supplied by the browser or a stale session is trusted.
        request.state.dashboard_role = "server_administrator"
        return {
            "id": guild["id"],
            "name": guild["name"],
            "icon": guild.get("icon"),
            "owner": bool(guild.get("owner")),
        }

    @app.get("/api/v1/guilds/{guild_id}/bot-status")
    async def bot_installation_status(guild_id: str, request: Request) -> dict[str, str]:
        """Check bot membership without disclosing its token or leaking guild access."""
        # Reuse the live OAuth permission check before querying bot membership.
        await guild_detail(guild_id, request)
        installation_id = app.state.installations.installation_for_guild(guild_id)
        if installation_id is not None:
            return {
                "status": "installed"
                if installation_id in app.state.agent_connections
                else "agent_offline"
            }
        if not configured.bot_token:
            return {"status": "not_configured"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{DISCORD_GUILD_URL}/{guild_id}",
                    headers={"Authorization": f"Bot {configured.bot_token}"},
                )
                if response.status_code == 404:
                    return {"status": "not_installed"}
                response.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(
                status_code=503,
                detail="Bot installation status is temporarily unavailable.",
            ) from None
        return {"status": "installed"}

    @app.get("/api/v1/guilds/{guild_id}/settings")
    async def guild_settings(guild_id: str, request: Request) -> dict[str, object]:
        """Return a whitelist of settings for a server the caller can manage."""
        await guild_detail(guild_id, request)
        if not role_allows(getattr(request.state, "dashboard_role", None), "settings.read"):
            raise HTTPException(status_code=403, detail="Server role does not permit reading settings.")
        runtime = app.state.bot_runtime
        if not guild_id.isdecimal():
            raise HTTPException(status_code=404, detail="Server not found or access denied.")
        if runtime is None:
            return await request_agent(
                app,
                guild_id,
                {"type": "get_guild_settings", "guild_id": guild_id},
            )
        try:
            guild = runtime.get_guild(int(guild_id))
            if guild is None:
                raise HTTPException(status_code=404, detail="Bot is not installed in this server.")
            settings_snapshot = runtime.settings(int(guild_id))
            if not isinstance(settings_snapshot, dict):
                raise ValueError("Invalid server settings snapshot.")
            return {
                key: settings_snapshot[key]
                for key in GUILD_SETTINGS_PUBLIC_FIELDS
                if key in settings_snapshot
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Server settings are temporarily unavailable.",
            ) from None
    @app.put("/api/v1/guilds/{guild_id}/settings")
    async def update_guild_settings(
        guild_id: str, request: Request, payload: dict[str, object]
    ) -> dict[str, object]:
        """Apply a narrow, validated settings update after live permission and CSRF checks."""
        session = _session_from_request(request)
        if not verify_csrf_token(session.csrf_token, request.headers.get("X-CSRF-Token")):
            raise HTTPException(status_code=403, detail="CSRF validation failed.")
        await guild_detail(guild_id, request)
        if not role_allows(getattr(request.state, "dashboard_role", None), "settings.write"):
            raise HTTPException(status_code=403, detail="Server role does not permit changing settings.")
        runtime = app.state.bot_runtime
        if not guild_id.isdecimal():
            raise HTTPException(status_code=404, detail="Server not found or access denied.")
        if runtime is None:
            try:
                changes = validate_automod_update(payload)
                return await request_agent(
                    app,
                    guild_id,
                    {
                        "type": "update_automod",
                        "guild_id": guild_id,
                        "actor_id": session.user_id,
                        "changes": changes,
                    },
                )
            except ConfigurationUpdateError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
        if runtime.get_guild(int(guild_id)) is None:
            raise HTTPException(status_code=404, detail="Bot is not installed in this server.")
        try:
            changes = validate_automod_update(payload)
            updated = apply_automod_update(runtime.store, int(guild_id), session.user_id, changes)
        except ConfigurationUpdateError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except Exception:
            raise HTTPException(status_code=503, detail="Settings could not be saved. No changes were retained.") from None
        return {"automod": updated}

    @app.get("/api/v1/guilds/{guild_id}/settings/history")
    async def guild_settings_history(guild_id: str, request: Request) -> list[dict]:
        """Return a bounded history of non-secret dashboard configuration changes."""
        await guild_detail(guild_id, request)
        if not role_allows(getattr(request.state, "dashboard_role", None), "audit.read"):
            raise HTTPException(status_code=403, detail="Server role does not permit reading configuration history.")
        runtime = app.state.bot_runtime
        if not guild_id.isdecimal():
            raise HTTPException(status_code=404, detail="Server not found or access denied.")
        if runtime is None:
            result = await request_agent(
                app,
                guild_id,
                {"type": "get_configuration_history", "guild_id": guild_id},
            )
            if not isinstance(result, dict) or not isinstance(result.get("events"), list):
                raise HTTPException(status_code=502, detail="Bot agent returned an invalid history response.")
            return result["events"]
        if runtime.get_guild(int(guild_id)) is None:
            raise HTTPException(status_code=404, detail="Bot is not installed in this server.")
        try:
            return get_configuration_history(runtime.store, int(guild_id))
        except ConfigurationUpdateError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except Exception:
            raise HTTPException(status_code=503, detail="Configuration history is unavailable.") from None

    @app.get("/auth/discord")
    async def discord_login() -> RedirectResponse:
        state = app.state.oauth_states.issue()
        params = {
            "client_id": configured.discord_client_id,
            "redirect_uri": configured.discord_redirect_uri,
            "response_type": "code",
            "scope": "identify guilds",
            "state": state,
        }
        response = RedirectResponse(f"{DISCORD_AUTHORIZE_URL}?{urlencode(params)}")
        response.set_cookie(
            "dashboard_oauth_state",
            state,
            httponly=True,
            secure=configured.environment == "production",
            samesite="lax",
            max_age=600,
            path="/auth/discord",
        )
        return response

    @app.get("/auth/discord/callback")
    async def discord_callback(request: Request, code: str | None = None,
                               state: str | None = None,
                               error: str | None = None) -> RedirectResponse:
        if error:
            raise HTTPException(status_code=400, detail="Discord authorization was not completed.")
        cookie_state = request.cookies.get("dashboard_oauth_state")
        if not state or not cookie_state or state != cookie_state:
            raise HTTPException(status_code=400, detail="OAuth state validation failed.")
        if not app.state.oauth_states.consume(state):
            raise HTTPException(status_code=400, detail="OAuth state is invalid or expired.")
        if not code:
            raise HTTPException(status_code=400, detail="Discord authorization code is missing.")

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                token_response = await client.post(
                    DISCORD_TOKEN_URL,
                    data={
                        "client_id": configured.discord_client_id,
                        "client_secret": configured.discord_client_secret,
                        "grant_type": "authorization_code",
                        "code": code,
                        "redirect_uri": configured.discord_redirect_uri,
                    },
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                token_response.raise_for_status()
                token_payload = token_response.json()
                access_token = token_payload["access_token"]
                if not isinstance(access_token, str) or not access_token:
                    raise ValueError("Discord returned an invalid access token.")
                user_response = await client.get(
                    DISCORD_USER_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                user_response.raise_for_status()
                user = user_response.json()
                user_id = user.get("id")
                if not isinstance(user_id, str) or not user_id.isdecimal():
                    raise ValueError("Discord returned an invalid user identifier.")
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                raise HTTPException(
                    status_code=502,
                    detail="Discord authentication could not be completed. Please try again.",
                ) from None

        session_id, _ = app.state.sessions.create(
            user_id,
            access_token=access_token,
            username=user.get("username"),
            avatar=user.get("avatar"),
        )
        response = RedirectResponse(configured.public_url + "/dashboard", status_code=303)
        response.delete_cookie("dashboard_oauth_state", path="/auth/discord")
        response.set_cookie(
            "dashboard_session",
            session_id,
            httponly=True,
            secure=configured.environment == "production",
            samesite="lax",
            max_age=3600,
            path="/",
        )
        return response

    @app.post("/auth/logout")
    async def logout(request: Request) -> JSONResponse:
        session_id = request.cookies.get("dashboard_session")
        if session_id:
            session = app.state.sessions.get(session_id)
            if session is not None and not verify_csrf_token(
                session.csrf_token, request.headers.get("X-CSRF-Token")
            ):
                raise HTTPException(status_code=403, detail="CSRF validation failed.")
            app.state.sessions.revoke(session_id)
        response = JSONResponse({"status": "ok"})
        response.delete_cookie("dashboard_session", path="/")
        return response

    return app
