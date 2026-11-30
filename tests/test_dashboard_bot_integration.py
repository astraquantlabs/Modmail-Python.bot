import asyncio
from types import SimpleNamespace

from bot.core import PyBot

def set_dashboard_environment(monkeypatch, **overrides):
    values = {
        "DASHBOARD_ENABLED": "true",
        "DASHBOARD_MODE": "integrated",
        "DASHBOARD_ENV": "test",
        "DASHBOARD_PUBLIC_URL": "http://localhost:5173",
        "DISCORD_CLIENT_ID": "123456789012345678",
        "DISCORD_CLIENT_SECRET": "oauth-client-secret",
        "DISCORD_REDIRECT_URI": "http://localhost:5173/auth/discord/callback",
        "SESSION_SECRET": "s" * 48,
        "CSRF_SECRET": "c" * 48,
        "OWNER_ID": "123456789012345678",
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setenv(key, value)

def test_dashboard_does_not_load_when_disabled(monkeypatch):
    monkeypatch.setenv("DASHBOARD_ENABLED", "false")
    bot = SimpleNamespace(dashboard_server=None, dashboard_task=None)

    asyncio.run(PyBot._start_integrated_dashboard(bot))

    assert bot.dashboard_server is None
    assert bot.dashboard_task is None

def test_integrated_dashboard_starts_in_bot_process_without_owning_signals(monkeypatch):
    import uvicorn
    import dashboard.backend.app.main as dashboard_main

    set_dashboard_environment(monkeypatch)
    created = {}

    class FakeServer:
        def __init__(self, config):
            self.config = config
            self.should_exit = False

        async def serve(self):
            created["served"] = True

    monkeypatch.setattr(uvicorn, "Config", lambda app, **kwargs: (app, kwargs))
    monkeypatch.setattr(uvicorn, "Server", FakeServer)
    monkeypatch.setattr(dashboard_main, "create_app", lambda settings, bot_runtime: (settings, bot_runtime))
    bot = SimpleNamespace(dashboard_server=None, dashboard_task=None)

    async def run_startup():
        await PyBot._start_integrated_dashboard(bot)
        await bot.dashboard_task

    asyncio.run(run_startup())

    assert bot.dashboard_server is not None
    assert bot.dashboard_server.config[0][1] is bot
    assert bot.dashboard_server.install_signal_handlers() is None
    assert created["served"] is True

def test_standalone_mode_does_not_start_a_second_api_inside_the_bot(monkeypatch):
    set_dashboard_environment(monkeypatch, DASHBOARD_MODE="standalone")
    bot = SimpleNamespace(dashboard_server=None, dashboard_task=None)

    asyncio.run(PyBot._start_integrated_dashboard(bot))

    assert bot.dashboard_server is None
    assert bot.dashboard_task is None

def test_standalone_bot_does_not_require_dashboard_oauth_credentials(monkeypatch):
    monkeypatch.setenv("DASHBOARD_ENABLED", "true")
    monkeypatch.setenv("DASHBOARD_MODE", "standalone")
    for key in (
        "DASHBOARD_PUBLIC_URL",
        "DISCORD_CLIENT_ID",
        "DISCORD_CLIENT_SECRET",
        "DISCORD_REDIRECT_URI",
        "SESSION_SECRET",
        "CSRF_SECRET",
    ):
        monkeypatch.delenv(key, raising=False)
    bot = SimpleNamespace(dashboard_server=None, dashboard_task=None)

    asyncio.run(PyBot._start_integrated_dashboard(bot))

    assert bot.dashboard_server is None
    assert bot.dashboard_task is None
