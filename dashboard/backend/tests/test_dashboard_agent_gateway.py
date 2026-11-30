"""Integration tests for installation registration and authenticated agent sockets."""
import json

from fastapi.testclient import TestClient

from dashboard.backend.app.config import DashboardSettings
from dashboard.backend.app.main import create_app
from dashboard.backend.app.agent_protocol import sign_agent_message


def make_settings():
    return DashboardSettings(
        enabled=True,
        environment="test",
        public_url="http://localhost:5173",
        discord_client_id="123456789012345678",
        discord_client_secret="client-secret",
        discord_redirect_uri="http://localhost:5173/auth/discord/callback",
        session_secret="s" * 48,
        csrf_secret="c" * 48,
        owner_id=123456789012345678,
    )


def authenticated_client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(tmp_path))
    client = TestClient(create_app(make_settings()))
    session_id, session = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-access-token"
    )
    client.cookies.set("dashboard_session", session_id)
    return client, session


def test_installation_registration_returns_token_once_and_lists_owned_installations(
    monkeypatch, tmp_path
):
    client, session = authenticated_client(monkeypatch, tmp_path)

    response = client.post(
        "/api/v1/installations",
        headers={"X-CSRF-Token": session.csrf_token},
    )

    assert response.status_code == 201
    created = response.json()
    assert created["installation_id"]
    assert len(created["agent_token"]) >= 32
    assert client.app.state.installations.authenticate(
        created["installation_id"], created["agent_token"]
    )
    listed = client.get("/api/v1/installations")
    assert listed.status_code == 200
    assert listed.json()[0]["installation_id"] == created["installation_id"]
    assert listed.json()[0]["status"] == "active"
    assert listed.json()[0]["connected"] is False
    assert listed.json()[0]["last_seen"] is None
    assert created["agent_token"] not in listed.text


def test_installation_rotation_and_revocation_require_csrf_and_owner(
    monkeypatch, tmp_path
):
    client, session = authenticated_client(monkeypatch, tmp_path)
    created = client.post(
        "/api/v1/installations",
        headers={"X-CSRF-Token": session.csrf_token},
    ).json()

    rejected = client.post(
        f"/api/v1/installations/{created['installation_id']}/rotate"
    )
    assert rejected.status_code == 403

    rotated = client.post(
        f"/api/v1/installations/{created['installation_id']}/rotate",
        headers={"X-CSRF-Token": session.csrf_token},
    )
    assert rotated.status_code == 200
    assert not client.app.state.installations.authenticate(
        created["installation_id"], created["agent_token"]
    )
    assert client.app.state.installations.authenticate(
        created["installation_id"], rotated.json()["agent_token"]
    )

    revoked = client.delete(
        f"/api/v1/installations/{created['installation_id']}",
        headers={"X-CSRF-Token": session.csrf_token},
    )
    assert revoked.status_code == 204
    assert not client.app.state.installations.authenticate(
        created["installation_id"], rotated.json()["agent_token"]
    )


def test_agent_websocket_accepts_authenticated_heartbeat_and_rejects_replay(
    monkeypatch, tmp_path
):
    client, session = authenticated_client(monkeypatch, tmp_path)
    created = client.post(
        "/api/v1/installations",
        headers={"X-CSRF-Token": session.csrf_token},
    ).json()
    payload = json.dumps(
        {"type": "heartbeat", "protocol_version": 1, "installation_id": created["installation_id"], "guild_ids": ["111111111111111111"]},
        separators=(",", ":"),
    ).encode()
    timestamp = int(__import__("time").time())
    nonce = "0123456789abcdef0123456789abcdef"
    signature = sign_agent_message(
        created["agent_token"].encode(), timestamp, nonce, payload
    )

    with client.websocket_connect(
        f"/api/v1/agent/{created['installation_id']}",
        headers={"Authorization": f"Bearer {created['agent_token']}"},
    ) as websocket:
        message = {
            "timestamp": timestamp,
            "nonce": nonce,
            "signature": signature,
            "payload": payload.decode(),
        }
        websocket.send_json(message)
        assert websocket.receive_json()["type"] == "ack"
        assert client.app.state.installations.can_access_guild(created["installation_id"], "111111111111111111")
        websocket.send_json(message)
        assert websocket.receive_json()["type"] == "error"


def test_agent_websocket_rejects_unknown_installation_or_bad_token(
    monkeypatch, tmp_path
):
    client, _ = authenticated_client(monkeypatch, tmp_path)

    with client.websocket_connect(
        "/api/v1/agent/not-a-real-installation",
        headers={"Authorization": "Bearer " + "x" * 48},
    ) as websocket:
        assert websocket.receive_json()["type"] == "error"


def test_agent_connection_signs_commands_and_resolves_correlated_responses():
    import asyncio

    from dashboard.backend.app.agent_gateway import AgentConnection
    from dashboard.backend.app.agent_protocol import verify_agent_message

    class FakeSocket:
        def __init__(self):
            self.sent = []
            self.sent_event = asyncio.Event()

        async def send_json(self, message):
            self.sent.append(message)
            self.sent_event.set()

    async def scenario():
        token = "z" * 48
        socket = FakeSocket()
        connection = AgentConnection(socket, "installation-123", token)
        connection.ready.set()
        request_task = asyncio.create_task(connection.request({
            "type": "get_guild_settings",
            "guild_id": "111111111111111111",
        }))
        await socket.sent_event.wait()
        envelope = socket.sent[0]
        payload = envelope["payload"].encode()
        verify_agent_message(
            token.encode(),
            envelope["timestamp"],
            envelope["nonce"],
            payload,
            envelope["signature"],
        )
        body = json.loads(payload)
        assert body["type"] == "command"
        assert body["protocol_version"] == 1
        assert body["command"]["type"] == "get_guild_settings"
        connection.deliver_response({
            "type": "response",
            "request_id": body["request_id"],
            "result": {"automod": {"spam": True}},
        })
        assert await request_task == {"automod": {"spam": True}}

    asyncio.run(scenario())


def test_remote_agent_routes_read_update_and_audit_server_settings(monkeypatch, tmp_path):
    import dashboard.backend.app.main as dashboard_main
    from bot.config import AUTOMOD_FEATURES

    class FakeDiscordResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{
                "id": "42",
                "name": "Remote server",
                "icon": None,
                "owner": True,
                "permissions": "0",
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
            return FakeDiscordResponse()

    monkeypatch.setattr(dashboard_main.httpx, "AsyncClient", FakeDiscordClient)
    calls = []

    async def fake_request_agent(app, guild_id, command):
        calls.append((guild_id, command))
        if command["type"] == "get_guild_settings":
            return {"automod": {feature: True for feature in AUTOMOD_FEATURES}}
        if command["type"] == "update_automod":
            return {"automod": command["changes"]}
        if command["type"] == "get_configuration_history":
            return {"events": [{"actor_id": "123", "changed_fields": ["automod.spam"]}]}
        raise AssertionError("Unexpected remote command")

    monkeypatch.setattr(dashboard_main, "request_agent", fake_request_agent)
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(tmp_path))
    client = TestClient(create_app(make_settings()))
    session_id, session = client.app.state.sessions.create(
        "123456789012345678", access_token="oauth-access-token"
    )
    client.cookies.set("dashboard_session", session_id)
    installation = client.app.state.installations.register(
        owner_user_id="123456789012345678"
    )
    client.app.state.installations.replace_agent_guilds(
        installation.installation_id, guild_ids=["42"]
    )

    settings = client.get("/api/v1/guilds/42/settings")
    assert settings.status_code == 200
    assert settings.json()["automod"]

    feature = next(iter(AUTOMOD_FEATURES))
    updated = client.put(
        "/api/v1/guilds/42/settings",
        json={"automod": {feature: False}},
        headers={"X-CSRF-Token": session.csrf_token},
    )
    assert updated.status_code == 200
    assert updated.json() == {"automod": {feature: False}}

    history = client.get("/api/v1/guilds/42/settings/history")
    assert history.status_code == 200
    assert history.json()[0]["actor_id"] == "123"
    assert [call[1]["type"] for call in calls] == [
        "get_guild_settings", "update_automod", "get_configuration_history"
    ]
