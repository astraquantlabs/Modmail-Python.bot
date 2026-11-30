"""FastAPI application factory for the optional Programming Bot dashboard."""
from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlencode

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from .config import DashboardSettings
from .security.oauth import OAuthStateStore
from .security.sessions import SessionStore

DISCORD_AUTHORIZE_URL = "https://discord.com/oauth2/authorize"
DISCORD_TOKEN_URL = "https://discord.com/api/oauth2/token"
DISCORD_USER_URL = "https://discord.com/api/users/@me"


def create_app(settings: DashboardSettings | Callable[[], DashboardSettings]) -> FastAPI:
    """Create an isolated dashboard API without starting the Discord bot."""
    configured = settings() if callable(settings) else settings
    if not configured.enabled:
        raise RuntimeError("Dashboard is disabled. Set DASHBOARD_ENABLED=true to enable it.")

    app = FastAPI(title="Programming Bot Dashboard API", version="1.0.0")
    app.state.settings = configured
    app.state.oauth_states = OAuthStateStore()
    app.state.sessions = SessionStore()

    @app.get("/api/v1/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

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
                access_token = token_response.json()["access_token"]
                user_response = await client.get(
                    DISCORD_USER_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                user_response.raise_for_status()
                user = user_response.json()
                user_id = user.get("id")
                if not isinstance(user_id, str) or not user_id.isdecimal():
                    raise ValueError("Discord returned an invalid user identifier.")
            except (httpx.HTTPError, KeyError, ValueError):
                raise HTTPException(
                    status_code=502,
                    detail="Discord authentication could not be completed. Please try again.",
                ) from None

        session_id, _ = app.state.sessions.create(user_id)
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
            app.state.sessions.revoke(session_id)
        response = JSONResponse({"status": "ok"})
        response.delete_cookie("dashboard_session", path="/")
        return response

    return app
