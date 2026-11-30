import json

import pytest

from dashboard.backend.app.agent_client import build_agent_url, send_heartbeat


def test_agent_url_uses_secure_websocket_and_keeps_token_out_of_url():
    assert build_agent_url(
        "https://dashboard.example", "installation-123"
    ) == "wss://dashboard.example/api/v1/agent/installation-123"
    with pytest.raises(ValueError):
        build_agent_url("https://dashboard.example/path?token=secret", "installation-123")


@pytest.mark.asyncio
async def test_agent_client_sends_signed_heartbeat_and_checks_ack(monkeypatch):
    import dashboard.backend.app.agent_client as agent_client

    sent = []

    class FakeSocket:
        async def send(self, message):
            sent.append(json.loads(message))

        async def recv(self):
            return json.dumps({"type": "ack", "installation_id": "installation-123"})

    class FakeConnection:
        async def __aenter__(self):
            return FakeSocket()

        async def __aexit__(self, *args):
            return None

    captured = {}

    def fake_connect(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeConnection()

    monkeypatch.setattr(agent_client.websockets, "connect", fake_connect)
    await send_heartbeat(
        "https://dashboard.example",
        "installation-123",
        "a" * 48,
    )

    assert captured["url"] == "wss://dashboard.example/api/v1/agent/installation-123"
    assert captured["additional_headers"] == {"Authorization": "Bearer " + "a" * 48}
    assert sent[0]["payload"]
    assert len(sent[0]["nonce"]) == 32
    assert len(sent[0]["signature"]) == 64
    assert json.loads(sent[0]["payload"])["type"] == "heartbeat"

@pytest.mark.asyncio
async def test_agent_runner_keeps_one_websocket_open_until_stopped(monkeypatch):
    import asyncio
    import dashboard.backend.app.agent_client as agent_client

    stop = asyncio.Event()
    sent = []
    connections = []

    class FakeSocket:
        async def send(self, message):
            sent.append(json.loads(message))

        async def recv(self):
            stop.set()
            return json.dumps({"type": "ack", "installation_id": "installation-123"})

    class FakeConnection:
        async def __aenter__(self):
            return FakeSocket()

        async def __aexit__(self, *args):
            return None

    def fake_connect(url, **kwargs):
        connections.append(url)
        return FakeConnection()

    monkeypatch.setattr(agent_client.websockets, "connect", fake_connect)
    await agent_client.run_agent_forever(
        "https://dashboard.example",
        "installation-123",
        "b" * 48,
        stop_event=stop,
        heartbeat_interval=1,
    )

    assert len(connections) == 1
    assert len(sent) == 1


@pytest.mark.asyncio
async def test_agent_client_verifies_and_answers_signed_dashboard_command():
    import dashboard.backend.app.agent_client as agent_client
    from dashboard.backend.app.agent_protocol import sign_agent_message, verify_agent_message

    token = "c" * 48
    timestamp = int(__import__("time").time())
    nonce = "abcdef0123456789abcdef0123456789"
    payload = json.dumps({
        "type": "command",
        "protocol_version": 1,
        "installation_id": "installation-123",
        "request_id": "request-123",
        "command": {"type": "health_snapshot"},
    }, separators=(",", ":"), sort_keys=True).encode()
    envelope = json.dumps({
        "timestamp": timestamp,
        "nonce": nonce,
        "signature": sign_agent_message(token.encode(), timestamp, nonce, payload),
        "payload": payload.decode(),
    })

    class FakeSocket:
        def __init__(self):
            self.sent = []

        async def recv(self):
            return envelope

        async def send(self, message):
            self.sent.append(json.loads(message))

    async def handler(command):
        assert command == {"type": "health_snapshot"}
        return {"status": "ready"}

    socket = FakeSocket()
    await agent_client._receive_and_handle_command(
        socket, "installation-123", token, handler, timeout_seconds=1,
        seen_nonces=set(),
    )

    response = socket.sent[0]
    response_payload = response["payload"].encode()
    verify_agent_message(
        token.encode(), response["timestamp"], response["nonce"],
        response_payload, response["signature"],
    )
    body = json.loads(response_payload)
    assert body["type"] == "response"
    assert body["request_id"] == "request-123"
    assert body["result"] == {"status": "ready"}
