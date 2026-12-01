"""Tenant-boundary tests for guild-to-installation agent dispatch."""

import asyncio

import pytest
from fastapi import HTTPException

from dashboard.backend.app.agent_gateway import request_agent


def test_agent_dispatch_rechecks_installation_guild_authorization():
    class Registry:
        def installation_for_guild(self, guild_id):
            return "installation-a"

        def can_access_guild(self, installation_id, guild_id):
            return False

    class Connection:
        called = False

        async def request(self, command):
            self.called = True
            return {"unexpected": True}

    connection = Connection()
    app = type("App", (), {})()
    app.state = type("State", (), {})()
    app.state.installations = Registry()
    app.state.agent_connections = {"installation-a": connection}

    async def scenario():
        with pytest.raises(HTTPException) as error:
            await request_agent(
                app,
                "111111111111111111",
                {"type": "get_guild_settings", "guild_id": "111111111111111111"},
            )
        assert error.value.status_code == 404
        assert connection.called is False

    asyncio.run(scenario())
