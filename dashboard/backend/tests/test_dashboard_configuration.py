import pytest

from dashboard.backend.app.configuration import (
    ConfigurationUpdateError,
    get_configuration_history,
    validate_automod_update,
)


def test_automod_update_accepts_only_known_boolean_features():
    assert validate_automod_update({"automod": {"spam": False, "links": True}}) == {
        "spam": False, "links": True
    }


@pytest.mark.parametrize("payload", [
    {},
    {"staff_role": 123},
    {"automod": {}},
    {"automod": {"unknown_feature": True}},
    {"automod": {"spam": "false"}},
    {"automod": {"spam": 0}},
    {"automod": {"spam": False}, "security": {"enabled": False}},
])
def test_automod_update_rejects_unknown_or_malformed_fields(payload):
    with pytest.raises(ConfigurationUpdateError):
        validate_automod_update(payload)


def test_configuration_history_is_scoped_and_limited():
    class Store:
        d = {"dashboard_config_history": [
            {"guild_id": 10, "actor_id": "1", "changed_fields": ["automod.spam"]},
            {"guild_id": 20, "actor_id": "2", "changed_fields": ["automod.links"]},
            {"guild_id": 10, "actor_id": "3", "changed_fields": ["automod.links"]},
        ]}

    assert [event["actor_id"] for event in get_configuration_history(Store(), 10)] == ["3", "1"]
    with pytest.raises(ConfigurationUpdateError):
        get_configuration_history(Store(), 10, limit=101)


def test_configuration_history_does_not_return_mutable_storage_references():
    class Store:
        d = {"dashboard_config_history": [
            {"guild_id": 10, "changed_fields": ["automod.spam"]},
        ]}

    result = get_configuration_history(Store(), 10)
    result[0]["changed_fields"].append("secret")
    assert Store.d["dashboard_config_history"][0]["changed_fields"] == ["automod.spam"]


def _dashboard_settings():
    from dashboard.backend.app.config import DashboardSettings
    return DashboardSettings(
        enabled=True, environment="test", public_url="http://localhost:5173",
        discord_client_id="123456789012345678", discord_client_secret="client-secret",
        discord_redirect_uri="http://localhost:5173/auth/discord/callback",
        session_secret="s" * 48, csrf_secret="c" * 48,
        owner_id=123456789012345678,
    )


def _client_with_runtime(monkeypatch, tmp_path, *, installed=True):
    from fastapi.testclient import TestClient
    import dashboard.backend.app.main as dashboard_main
    from bot.store import Store

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{
                "id": "42", "name": "Test server", "icon": None,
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

    class Runtime:
        def __init__(self):
            self.store = Store(tmp_path / "state.json")

        def get_guild(self, guild_id):
            return object() if installed and guild_id == 42 else None

        def settings(self, guild_id):
            return self.store.guild(guild_id)

    runtime = Runtime()
    app = dashboard_main.create_app(_dashboard_settings, bot_runtime=runtime)
    client = TestClient(app)
    session_id, session = app.state.sessions.create(
        "123456789012345678", access_token="oauth-access-token"
    )
    client.cookies.set("dashboard_session", session_id)
    return client, session, runtime


def test_settings_update_requires_csrf_and_persists_only_allowlisted_fields(monkeypatch, tmp_path):
    client, session, runtime = _client_with_runtime(monkeypatch, tmp_path)

    denied = client.put("/api/v1/guilds/42/settings", json={"automod": {"spam": False}})
    accepted = client.put(
        "/api/v1/guilds/42/settings",
        json={"automod": {"spam": False, "links": True}},
        headers={"X-CSRF-Token": session.csrf_token},
    )

    assert denied.status_code == 403
    assert accepted.status_code == 200
    assert accepted.json() == {"automod": {"spam": False, "links": True}}
    assert runtime.store.guild(42)["automod"]["spam"] is False
    assert runtime.store.guild(42)["automod"]["links"] is True


def test_settings_update_rejects_unknown_fields_without_mutating_storage(monkeypatch, tmp_path):
    client, session, runtime = _client_with_runtime(monkeypatch, tmp_path)
    before = dict(runtime.store.guild(42)["automod"])

    response = client.put(
        "/api/v1/guilds/42/settings",
        json={"automod": {"spam": False}, "security": {"enabled": False}},
        headers={"X-CSRF-Token": session.csrf_token},
    )

    assert response.status_code == 422
    assert runtime.store.guild(42)["automod"] == before
    assert runtime.store.d.get("dashboard_config_history", []) == []


def test_settings_update_rejects_when_bot_is_not_installed(monkeypatch, tmp_path):
    client, session, runtime = _client_with_runtime(monkeypatch, tmp_path, installed=False)

    response = client.put(
        "/api/v1/guilds/42/settings",
        json={"automod": {"spam": False}},
        headers={"X-CSRF-Token": session.csrf_token},
    )

    assert response.status_code == 404
    assert runtime.store.d.get("dashboard_config_history", []) == []


def test_settings_history_is_scoped_to_the_requested_guild(monkeypatch, tmp_path):
    client, session, runtime = _client_with_runtime(monkeypatch, tmp_path)
    runtime.store.d["dashboard_config_history"] = [
        {"guild_id": 42, "actor_id": "123456789012345678", "changed_fields": ["automod.spam"]},
        {"guild_id": 99, "actor_id": "999", "changed_fields": ["automod.links"]},
    ]

    response = client.get("/api/v1/guilds/42/settings/history")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["guild_id"] == 42


def test_settings_update_rolls_back_memory_when_storage_save_fails(monkeypatch, tmp_path):
    client, session, runtime = _client_with_runtime(monkeypatch, tmp_path)
    original = dict(runtime.store.guild(42)["automod"])

    def fail_save():
        raise OSError("disk unavailable")

    monkeypatch.setattr(runtime.store, "save", fail_save)
    response = client.put(
        "/api/v1/guilds/42/settings",
        json={"automod": {"spam": False}},
        headers={"X-CSRF-Token": session.csrf_token},
    )

    assert response.status_code == 503
    assert runtime.store.guild(42)["automod"] == original
    assert runtime.store.d.get("dashboard_config_history", []) == []

def test_configuration_updates_and_history_survive_sqlite_reopen(tmp_path):
    from bot.sqlite_store import SQLiteStore
    from dashboard.backend.app.configuration import apply_automod_update

    database = tmp_path / "dashboard-state.sqlite3"
    store = SQLiteStore(database)
    try:
        changed = apply_automod_update(
            store, 42, "123456789012345678", {"spam": False, "links": True}
        )
        assert changed == {"spam": False, "links": True}
    finally:
        store.close()

    reopened = SQLiteStore(database)
    try:
        assert reopened.guild(42)["automod"]["spam"] is False
        assert reopened.guild(42)["automod"]["links"] is True
        history = get_configuration_history(reopened, 42)
        assert len(history) == 1
        assert history[0]["actor_id"] == "123456789012345678"
        assert history[0]["changed_fields"] == ["automod.links", "automod.spam"]
    finally:
        reopened.close()


def test_dashboard_settings_read_requires_the_derived_server_role(monkeypatch, tmp_path):
    import dashboard.backend.app.main as dashboard_main

    client, _, _ = _client_with_runtime(monkeypatch, tmp_path)
    original = dashboard_main.role_allows

    def deny_settings_read(role, permission):
        if permission == "settings.read":
            return False
        return original(role, permission)

    monkeypatch.setattr(dashboard_main, "role_allows", deny_settings_read)
    response = client.get("/api/v1/guilds/42/settings")

    assert response.status_code == 403
    assert response.json()["detail"] == "Server role does not permit reading settings."

def test_storage_rejects_malformed_dashboard_configuration_history():
    from bot.store import Store

    valid = {
        "settings": {},
        "dashboard_config_history": [{
            "guild_id": 42,
            "actor_id": "123456789012345678",
            "changed_fields": ["automod.spam"],
            "timestamp": "2026-11-30T12:00:00+00:00",
        }],
    }
    Store._validate_loaded_data(valid)

    malformed = {
        "settings": {},
        "dashboard_config_history": [{
            "guild_id": "42",
            "actor_id": "not-a-discord-id",
            "changed_fields": ["security.secret"],
            "timestamp": "not-a-timestamp",
        }],
    }
    with pytest.raises(ValueError):
        Store._validate_loaded_data(malformed)

