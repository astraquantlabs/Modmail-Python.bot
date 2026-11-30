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
