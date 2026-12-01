"""Real WebSocket end-to-end test for the central API and bot-side agent."""

import asyncio
import socket

import pytest
import uvicorn

from dashboard.backend.app.agent_client import run_agent_forever
from dashboard.backend.app.agent_gateway import request_agent
from dashboard.backend.app.config import DashboardSettings
from dashboard.backend.app.main import create_app


@pytest.mark.asyncio
async def test_real_api_websocket_and_bot_agent_complete_signed_rpc(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(tmp_path))
    settings = DashboardSettings(
        enabled=True,
        environment="test",
        public_url="http://localhost:5173",
        discord_client_id="123456789012345678",
        discord_client_secret="test-client-secret",
        discord_redirect_uri="http://localhost:5173/auth/discord/callback",
        session_secret="s" * 48,
        csrf_secret="c" * 48,
        owner_id=123456789012345678,
    )
    app = create_app(settings)
    installation = app.state.installations.register(
        owner_user_id="123456789012345678"
    )
    guild_id = "111111111111111111"

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.setblocking(False)
    port = listener.getsockname()[1]

    server = uvicorn.Server(
        uvicorn.Config(app, log_level="critical", lifespan="off")
    )
    server_task = asyncio.create_task(server.serve(sockets=[listener]))
    stop_agent = asyncio.Event()

    async def command_handler(command):
        assert command == {"type": "health_snapshot"}
        return {"status": "ready", "guild_count": 7}

    agent_task = None
    try:
        for _ in range(200):
            if server.started:
                break
            await asyncio.sleep(0.025)
        assert server.started is True

        agent_task = asyncio.create_task(
            run_agent_forever(
                f"http://127.0.0.1:{port}",
                installation.installation_id,
                installation.agent_token,
                stop_event=stop_agent,
                heartbeat_interval=1,
                guild_ids_provider=lambda: [guild_id],
                command_handler=command_handler,
            )
        )

        connection = None
        for _ in range(200):
            connection = app.state.agent_connections.get(installation.installation_id)
            if connection is not None and connection.ready.is_set():
                break
            await asyncio.sleep(0.025)

        assert connection is not None and connection.ready.is_set()
        assert app.state.installations.can_access_guild(
            installation.installation_id, guild_id
        )

        result = await asyncio.wait_for(
            request_agent(app, guild_id, {"type": "health_snapshot"}),
            timeout=5,
        )
        assert result == {"status": "ready", "guild_count": 7}
    finally:
        stop_agent.set()
        if agent_task is not None:
            try:
                await asyncio.wait_for(agent_task, timeout=3)
            except asyncio.TimeoutError:
                agent_task.cancel()
                await asyncio.gather(agent_task, return_exceptions=True)
        server.should_exit = True
        await asyncio.wait_for(server_task, timeout=5)
        listener.close()
