from fastapi.testclient import TestClient

from dashboard.backend.app.config import DashboardSettings
from dashboard.backend.app.main import create_app


def settings():
    return DashboardSettings(
        enabled=True,
        environment="test",
        public_url="http://localhost:5173",
        discord_client_id="123456789012345678",
        discord_client_secret="client-secret-for-tests",
        discord_redirect_uri="http://localhost:5173/auth/discord/callback",
        session_secret="s" * 48,
        csrf_secret="c" * 48,
        owner_id=123456789012345678,
    )


def test_health_endpoint_does_not_disclose_configuration_or_secrets():
    client = TestClient(create_app(settings))
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "client-secret-for-tests" not in response.text


def test_login_redirects_to_discord_with_required_scopes_and_state():
    client = TestClient(create_app(settings))
    response = client.get("/auth/discord", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"].startswith("https://discord.com/oauth2/authorize?")
    assert "scope=identify+guilds" in response.headers["location"]
    assert response.headers.get("set-cookie", "").startswith("dashboard_oauth_state=")


def test_callback_rejects_missing_or_invalid_state():
    client = TestClient(create_app(settings))
    response = client.get(
        "/auth/discord/callback",
        params={"code": "authorization-code", "state": "forged"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert "state" in response.text.lower()


def test_logout_without_session_is_safe_and_clears_cookie():
    client = TestClient(create_app(settings))
    response = client.post("/auth/logout")

    assert response.status_code in (200, 204)
    assert "dashboard_session=" in response.headers.get("set-cookie", "")


def test_successful_discord_callback_creates_server_side_session(monkeypatch):
    import asyncio
    from urllib.parse import parse_qs, urlsplit

    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    class FakeDiscordClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_TOKEN_URL
            assert kwargs["data"]["client_secret"] == "client-secret-for-tests"
            return FakeResponse({"access_token": "test-access-token"})

        async def get(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_USER_URL
            assert kwargs["headers"]["Authorization"] == "Bearer test-access-token"
            return FakeResponse({"id": "123456789012345678", "username": "tester"})

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    client = TestClient(create_app(settings))

    login = client.get("/auth/discord", follow_redirects=False)
    state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
    callback = client.get(
        "/auth/discord/callback",
        params={"code": "valid-code", "state": state},
        follow_redirects=False,
    )

    assert callback.status_code == 303
    assert callback.headers["location"] == "http://localhost:5173/dashboard"
    session_cookie = callback.cookies.get("dashboard_session")
    assert session_cookie
    assert client.cookies.get("dashboard_session") == session_cookie
    assert client.cookies.get("dashboard_oauth_state") is None
    assert client.app.state.sessions.get(session_cookie).user_id == "123456789012345678"


def test_discord_callback_rejects_replayed_oauth_state():
    from urllib.parse import parse_qs, urlsplit

    client = TestClient(create_app(settings))
    login = client.get("/auth/discord", follow_redirects=False)
    state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
    first = client.get(
        "/auth/discord/callback",
        params={"code": "first-code", "state": state},
        follow_redirects=False,
    )
    replay = client.get(
        "/auth/discord/callback",
        params={"code": "second-code", "state": state},
        follow_redirects=False,
    )

    assert first.status_code == 502  # The fake Discord exchange is intentionally absent.
    assert replay.status_code == 400
    assert "state" in replay.text.lower()
