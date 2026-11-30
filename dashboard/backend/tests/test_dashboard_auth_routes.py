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
        def __init__(self, *args, **kwargs):
            pass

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
        params={"state": state},
        follow_redirects=False,
    )
    replay = client.get(
        "/auth/discord/callback",
        params={"code": "second-code", "state": state},
        follow_redirects=False,
    )

    assert first.status_code == 400  # Missing code is rejected after state consumption.
    assert replay.status_code == 400
    assert "state" in replay.text.lower()


def test_current_user_endpoint_requires_a_valid_dashboard_session():
    client = TestClient(create_app(settings))

    response = client.get("/api/v1/me")

    assert response.status_code == 401


def test_current_user_endpoint_returns_only_safe_profile_fields():
    client = TestClient(create_app(settings))
    session_id, _ = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": "123456789012345678",
        "username": None,
        "avatar": None,
        "csrf_token": client.app.state.sessions.get(session_id).csrf_token,
        "is_bot_owner": True,
    }
    assert "access_token" not in response.text


def test_guild_endpoint_filters_to_guilds_user_can_manage(monkeypatch):
    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {"id": "1", "name": "Owned", "icon": None, "owner": True, "permissions": "0"},
                {"id": "2", "name": "Manageable", "icon": "abc", "owner": False, "permissions": "32"},
                {"id": "3", "name": "Viewer only", "icon": None, "owner": False, "permissions": "0"},
            ]

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_GUILDS_URL
            assert kwargs["headers"]["Authorization"] == "Bearer oauth-token"
            return FakeResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    client = TestClient(create_app(settings))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds")

    assert response.status_code == 200
    assert [guild["id"] for guild in response.json()] == ["1", "2"]
    assert "permissions" not in response.text
    assert "oauth-token" not in response.text


def test_guild_endpoint_rejects_unauthenticated_requests():
    client = TestClient(create_app(settings))

    response = client.get("/api/v1/guilds")

    assert response.status_code == 401


def test_logout_requires_csrf_token_for_authenticated_session():
    client = TestClient(create_app(settings))
    session_id, session = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    rejected = client.post("/auth/logout")
    accepted = client.post("/auth/logout", headers={"X-CSRF-Token": session.csrf_token})

    assert rejected.status_code == 403
    assert accepted.status_code == 200
    assert client.app.state.sessions.get(session_id) is None


def test_current_user_response_includes_session_csrf_token():
    client = TestClient(create_app(settings))
    session_id, session = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json()["csrf_token"] == session.csrf_token


def test_current_user_endpoint_identifies_global_owner_only_from_configured_owner_id():
    client = TestClient(create_app(settings))
    session_id, _ = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json()["is_bot_owner"] is True


def test_current_user_endpoint_does_not_grant_global_owner_to_other_users():
    configured = settings()
    configured = DashboardSettings(**{**configured.__dict__, "owner_id": 999999999999999999})
    client = TestClient(create_app(configured))
    session_id, _ = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json()["is_bot_owner"] is False


def test_guild_detail_rechecks_manage_permission_on_each_request(monkeypatch):
    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {"id": "42", "name": "Allowed server", "icon": None, "owner": False, "permissions": "32"},
            ]

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_GUILDS_URL
            return FakeResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    client = TestClient(create_app(settings))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds/42")

    assert response.status_code == 200
    assert response.json() == {
        "id": "42",
        "name": "Allowed server",
        "icon": None,
        "owner": False,
    }


def test_guild_detail_denies_servers_without_manage_permission(monkeypatch):
    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {"id": "42", "name": "Viewer server", "icon": None, "owner": False, "permissions": "0"},
            ]

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_GUILDS_URL
            return FakeResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    client = TestClient(create_app(settings))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds/42")

    assert response.status_code == 404

def test_bot_installation_status_is_unknown_when_bot_token_is_not_configured(monkeypatch):
    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{
                "id": "42", "name": "Allowed", "icon": None,
                "owner": True, "permissions": "0",
            }]

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_GUILDS_URL
            return FakeResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    client = TestClient(create_app(settings()))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds/42/bot-status")

    assert response.status_code == 200
    assert response.json() == {"status": "not_configured"}


def test_bot_installation_status_confirms_installed_guild_without_exposing_bot_token(monkeypatch):
    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        status_code = 200

        def __init__(self, payload=None):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            if url == dashboard_main.DISCORD_GUILDS_URL:
                return FakeResponse([{
                    "id": "42", "name": "Allowed", "icon": None,
                    "owner": True, "permissions": "0",
                }])
            assert url == f"{dashboard_main.DISCORD_GUILD_URL}/42"
            assert kwargs["headers"]["Authorization"] == "Bot private-bot-token"
            return FakeResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    configured = DashboardSettings(**{
        **settings().__dict__,
        "bot_token": "private-bot-token",
    })
    client = TestClient(create_app(configured))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds/42/bot-status")

    assert response.status_code == 200
    assert response.json() == {"status": "installed"}
    assert "private-bot-token" not in response.text


def test_bot_installation_status_reports_not_installed_for_discord_404(monkeypatch):
    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def __init__(self, payload=None, status_code=200):
            self.payload = payload
            self.status_code = status_code

        def json(self):
            return self.payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise dashboard_main.httpx.HTTPStatusError(
                    "not found",
                    request=None,
                    response=dashboard_main.httpx.Response(self.status_code),
                )

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            if url == dashboard_main.DISCORD_GUILDS_URL:
                return FakeResponse([{
                    "id": "42", "name": "Allowed", "icon": None,
                    "owner": True, "permissions": "0",
                }])
            return FakeResponse(status_code=404)

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    configured = DashboardSettings(**{**settings().__dict__, "bot_token": "private-bot-token"})
    client = TestClient(create_app(configured))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds/42/bot-status")

    assert response.status_code == 200
    assert response.json() == {"status": "not_installed"}


def test_bot_installation_status_requires_dashboard_authentication():
    client = TestClient(create_app(settings()))

    response = client.get("/api/v1/guilds/42/bot-status")

    assert response.status_code == 401

def test_overview_endpoint_requires_dashboard_authentication():
    client = TestClient(create_app(settings()))

    response = client.get("/api/v1/overview")

    assert response.status_code == 401


def test_overview_endpoint_reports_api_uptime_without_fabricating_bot_metrics():
    client = TestClient(create_app(settings()))
    session_id, _ = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/overview")

    assert response.status_code == 200
    payload = response.json()
    assert payload["api"]["status"] == "ready"
    assert payload["api"]["uptime_seconds"] >= 0
    assert payload["bot"]["status"] == "not_connected"
    assert payload["bot"]["metrics_available"] is False

def test_overview_exposes_real_bot_health_only_to_configured_global_owner():
    class FakeBotRuntime:
        def health_snapshot(self):
            return {
                "status": "ready",
                "gateway_ready": True,
                "storage_status": "ok",
                "shard_count": 2,
                "active_shards": 2,
                "guild_count": 42,
                "latency_ms": 35.2,
                "uptime_seconds": 3600,
                "storage": {"backend": "sqlite", "size_bytes": 1234},
                "token": "must-never-be-returned",
            }

    client = TestClient(create_app(settings(), bot_runtime=FakeBotRuntime()))
    session_id, _ = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/overview")

    assert response.status_code == 200
    assert response.json()["bot"] == {
        "status": "ready",
        "gateway_ready": True,
        "storage_status": "ok",
        "shard_count": 2,
        "active_shards": 2,
        "guild_count": 42,
        "latency_ms": 35.2,
        "uptime_seconds": 3600,
        "storage_backend": "sqlite",
        "metrics_available": True,
    }
    assert "must-never-be-returned" not in response.text


def test_overview_hides_global_bot_metrics_from_non_owner_users():
    class FakeBotRuntime:
        def health_snapshot(self):
            return {"status": "ready", "guild_count": 999}

    configured = DashboardSettings(**{**settings().__dict__, "owner_id": 999999999999999999})
    client = TestClient(create_app(configured, bot_runtime=FakeBotRuntime()))
    session_id, _ = client.app.state.sessions.create("123456789012345678")
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/overview")

    assert response.status_code == 200
    assert response.json()["bot"] == {
        "status": "restricted",
        "metrics_available": False,
    }

def test_guild_settings_are_returned_only_for_authorized_servers_and_safe_fields(monkeypatch):
    class FakeGuild:
        id = 42

    class FakeBotRuntime:
        def get_guild(self, guild_id):
            assert guild_id == 42
            return FakeGuild()

        def settings(self, guild_id):
            assert guild_id == 42
            return {
                "staff_role": 101,
                "automod": {"spam": True},
                "security": {"anti_nuke": {"enabled": True}},
                "mm_threads": {"private": "ticket-state"},
                "private_note": "must-not-be-returned",
            }

    import dashboard.backend.app.main as dashboard_main

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{
                "id": "42", "name": "Allowed", "icon": None,
                "owner": True, "permissions": "0",
            }]

    class FakeDiscordClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, **kwargs):
            assert url == dashboard_main.DISCORD_GUILDS_URL
            return FakeResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    client = TestClient(create_app(settings(), bot_runtime=FakeBotRuntime()))
    session_id, _ = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-token"
    )
    client.cookies.set("dashboard_session", session_id)

    response = client.get("/api/v1/guilds/42/settings")

    assert response.status_code == 200
    assert response.json() == {
        "staff_role": 101,
        "automod": {"spam": True},
        "security": {"anti_nuke": {"enabled": True}},
    }
    assert "ticket-state" not in response.text
    assert "must-not-be-returned" not in response.text
