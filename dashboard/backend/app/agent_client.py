"""Outbound WebSocket client for self-hosted Programming Bot installations."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import secrets
import time
from urllib.parse import urlsplit, urlunsplit

import websockets

from .agent_protocol import AGENT_PROTOCOL_VERSION, sign_agent_message, verify_agent_message


def build_agent_url(dashboard_url: str, installation_id: str) -> str:
    """Convert a dashboard origin to its agent WebSocket endpoint."""
    if not isinstance(dashboard_url, str) or not isinstance(installation_id, str):
        raise ValueError("Dashboard URL and installation ID are required.")
    parsed = urlsplit(dashboard_url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise ValueError("Dashboard URL must be an HTTP(S) origin without a path or query.")
    if not installation_id or any(
        character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
        for character in installation_id
    ):
        raise ValueError("Installation ID contains unsupported characters.")
    scheme = "wss" if parsed.scheme == "https" else "ws"
    return urlunsplit((scheme, parsed.netloc, f"/api/v1/agent/{installation_id}", "", ""))


async def _send_signed_heartbeat(
    socket,
    installation_id: str,
    agent_token: str,
    guild_ids_provider: Callable[[], list[str]] | None = None,
) -> None:
    guild_ids = guild_ids_provider() if guild_ids_provider is not None else []
    if not isinstance(guild_ids, list) or any(
        not isinstance(guild_id, str) or not guild_id.isdecimal()
        for guild_id in guild_ids
    ):
        raise ValueError("Guild ID provider must return a list of Discord snowflake strings.")
    timestamp = int(time.time())
    nonce = secrets.token_hex(16)
    payload = json.dumps(
        {"type": "heartbeat", "protocol_version": AGENT_PROTOCOL_VERSION, "installation_id": installation_id, "guild_ids": guild_ids},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    signature = sign_agent_message(
        agent_token.encode("utf-8"), timestamp, nonce, payload
    )
    envelope = json.dumps(
        {
            "timestamp": timestamp,
            "nonce": nonce,
            "signature": signature,
            "payload": payload.decode("utf-8"),
        },
        separators=(",", ":"),
    )
    await socket.send(envelope)
    response = json.loads(await asyncio.wait_for(socket.recv(), 10.0))
    if (
        not isinstance(response, dict)
        or response.get("type") != "ack"
        or response.get("installation_id") != installation_id
    ):
        raise ConnectionError("Dashboard did not acknowledge the agent heartbeat.")


async def _receive_and_handle_command(
    socket,
    installation_id: str,
    agent_token: str,
    command_handler: Callable[[dict], object] | None,
    *,
    timeout_seconds: float,
    seen_nonces: set[str],
) -> None:
    """Verify one signed control-plane command and return a signed result."""
    envelope = json.loads(await asyncio.wait_for(socket.recv(), timeout_seconds))
    timestamp = envelope["timestamp"]
    nonce = envelope["nonce"]
    signature = envelope["signature"]
    payload_text = envelope["payload"]
    if not isinstance(payload_text, str) or nonce in seen_nonces:
        raise ValueError("Dashboard command envelope is invalid or replayed.")
    payload = payload_text.encode("utf-8")
    verify_agent_message(
        agent_token.encode("utf-8"), timestamp, nonce, payload, signature,
        max_clock_skew_seconds=30,
    )
    seen_nonces.add(nonce)
    if len(seen_nonces) > 1024:
        seen_nonces.clear()
        seen_nonces.add(nonce)
    body = json.loads(payload_text)
    if (
        not isinstance(body, dict)
        or body.get("type") != "command"
        or body.get("protocol_version") != AGENT_PROTOCOL_VERSION
        or body.get("installation_id") != installation_id
        or not isinstance(body.get("request_id"), str)
        or not isinstance(body.get("command"), dict)
    ):
        raise ValueError("Dashboard command payload is invalid.")

    response_body = {
        "type": "response",
        "protocol_version": AGENT_PROTOCOL_VERSION,
        "installation_id": installation_id,
        "request_id": body["request_id"],
    }
    try:
        if command_handler is None:
            raise RuntimeError("No bot runtime command handler is configured.")
        result = await command_handler(body["command"])
        json.dumps(result)
        response_body["result"] = result
    except Exception:
        response_body["error"] = "The bot could not complete the requested operation."

    response_payload = json.dumps(
        response_body, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    response_timestamp = int(time.time())
    response_nonce = secrets.token_hex(16)
    response_signature = sign_agent_message(
        agent_token.encode("utf-8"),
        response_timestamp,
        response_nonce,
        response_payload,
    )
    await socket.send(json.dumps({
        "timestamp": response_timestamp,
        "nonce": response_nonce,
        "signature": response_signature,
        "payload": response_payload.decode("utf-8"),
    }, separators=(",", ":")))


async def send_heartbeat(
    dashboard_url: str,
    installation_id: str,
    agent_token: str,
    *,
    timeout_seconds: float = 10.0,
    guild_ids: list[str] | None = None,
) -> None:
    """Connect, send one signed heartbeat, and require its matching acknowledgement."""
    if not isinstance(agent_token, str) or len(agent_token) < 32:
        raise ValueError("Agent token is malformed.")
    if timeout_seconds <= 0:
        raise ValueError("Timeout must be positive.")
    url = build_agent_url(dashboard_url, installation_id)
    async with websockets.connect(
        url,
        additional_headers={"Authorization": f"Bearer {agent_token}"},
        open_timeout=timeout_seconds,
        close_timeout=timeout_seconds,
        ping_interval=20,
        ping_timeout=20,
        max_size=16_384,
    ) as socket:
        await _send_signed_heartbeat(
            socket, installation_id, agent_token, lambda: guild_ids or []
        )


async def run_agent_forever(
    dashboard_url: str,
    installation_id: str,
    agent_token: str,
    *,
    stop_event: asyncio.Event | None = None,
    heartbeat_interval: float = 20.0,
    maximum_backoff: float = 60.0,
    guild_ids_provider: Callable[[], list[str]] | None = None,
    command_handler: Callable[[dict], object] | None = None,
) -> None:
    """Maintain one outbound connection and process authenticated dashboard commands."""
    if not isinstance(agent_token, str) or len(agent_token) < 32:
        raise ValueError("Agent token is malformed.")
    if heartbeat_interval < 1 or maximum_backoff < 1:
        raise ValueError("Heartbeat interval and maximum backoff must be positive.")
    url = build_agent_url(dashboard_url, installation_id)
    stop = stop_event or asyncio.Event()
    backoff = 1.0
    while not stop.is_set():
        try:
            async with websockets.connect(
                url,
                additional_headers={"Authorization": f"Bearer {agent_token}"},
                open_timeout=10.0,
                close_timeout=10.0,
                ping_interval=20,
                ping_timeout=20,
                max_size=16_384,
            ) as socket:
                backoff = 1.0
                seen_server_nonces: set[str] = set()
                while not stop.is_set():
                    await _send_signed_heartbeat(
                        socket, installation_id, agent_token, guild_ids_provider
                    )
                    if stop.is_set():
                        break
                    try:
                        await _receive_and_handle_command(
                            socket,
                            installation_id,
                            agent_token,
                            command_handler,
                            timeout_seconds=heartbeat_interval,
                            seen_nonces=seen_server_nonces,
                        )
                    except asyncio.TimeoutError:
                        continue
        except asyncio.CancelledError:
            raise
        except Exception:
            try:
                await asyncio.wait_for(stop.wait(), timeout=backoff)
            except asyncio.TimeoutError:
                backoff = min(backoff * 2, maximum_backoff)
