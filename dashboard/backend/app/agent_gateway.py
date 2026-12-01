"""Authenticated installation management and bot-agent WebSocket transport."""
from __future__ import annotations

import asyncio
import json
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from .agent_protocol import (
    AGENT_PROTOCOL_VERSION,
    AgentAuthenticationError,
    sign_agent_message,
    verify_and_consume_agent_message,
)
from .installations import InstallationAccessError
from .security.csrf import verify_csrf_token

router = APIRouter()


class AgentConnection:
    """One authenticated live agent connection with correlated request/response calls."""

    def __init__(self, websocket: WebSocket, installation_id: str, token: str):
        self.websocket = websocket
        self.installation_id = installation_id
        self._secret = token.encode("utf-8")
        self._pending: dict[str, asyncio.Future] = {}
        self._send_lock = asyncio.Lock()
        self.ready = asyncio.Event()

    async def request(self, command: dict, *, timeout_seconds: float = 15.0):
        await asyncio.wait_for(self.ready.wait(), timeout_seconds)
        request_id = secrets.token_hex(16)
        payload = json.dumps(
            {
                "type": "command",
                "protocol_version": AGENT_PROTOCOL_VERSION,
                "installation_id": self.installation_id,
                "request_id": request_id,
                "command": command,
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        timestamp = int(time.time())
        nonce = secrets.token_hex(16)
        envelope = {
            "timestamp": timestamp,
            "nonce": nonce,
            "signature": sign_agent_message(
                self._secret, timestamp, nonce, payload
            ),
            "payload": payload.decode("utf-8"),
        }
        future = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future
        try:
            await self.send_json(envelope)
            return await asyncio.wait_for(future, timeout_seconds)
        finally:
            self._pending.pop(request_id, None)

    async def send_json(self, message: dict) -> None:
        async with self._send_lock:
            await self.websocket.send_json(message)

    def deliver_response(self, body: dict) -> bool:
        request_id = body.get("request_id")
        future = self._pending.get(request_id)
        if future is None or future.done():
            return False
        error = body.get("error")
        if error:
            future.set_exception(RuntimeError(str(error)[:300]))
        else:
            future.set_result(body.get("result"))
        return True


async def request_agent(app, guild_id: str, command: dict):
    """Send a narrowly defined command to the active agent assigned to a guild."""
    installation_id = app.state.installations.installation_for_guild(guild_id)
    if installation_id is None:
        raise HTTPException(status_code=503, detail="No unique active bot installation reports this server.")
    # Defense in depth: do not dispatch a command solely because a lookup
    # returned an installation. Re-check the exact installation/guild pair.
    if not app.state.installations.can_access_guild(installation_id, guild_id):
        raise HTTPException(status_code=404, detail="Server not found or access denied.")
    connection = app.state.agent_connections.get(installation_id)
    if connection is None:
        raise HTTPException(status_code=503, detail="The bot agent for this server is offline.")
    try:
        return await connection.request(command)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="The bot agent did not respond in time.") from None
    except Exception:
        raise HTTPException(status_code=503, detail="The bot agent could not complete this request.") from None


def _session(request: Request):
    session = request.app.state.sessions.get(
        request.cookies.get("dashboard_session")
    )
    if session is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return session


def _csrf(request: Request, session) -> None:
    if not verify_csrf_token(
        session.csrf_token, request.headers.get("X-CSRF-Token")
    ):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")


@router.post("/api/v1/installations", status_code=201)
async def register_installation(request: Request):
    """Register a self-hosted bot and return its agent token exactly once."""
    session = _session(request)
    _csrf(request, session)
    credential = request.app.state.installations.register(
        owner_user_id=session.user_id
    )
    return {
        "installation_id": credential.installation_id,
        "agent_token": credential.agent_token,
    }


@router.get("/api/v1/installations")
async def list_installations(request: Request):
    """List metadata for installations owned by the signed-in Discord user."""
    session = _session(request)
    items = request.app.state.installations.list_owned(
        owner_user_id=session.user_id
    )
    for item in items:
        installation_id = item["installation_id"]
        item["connected"] = installation_id in request.app.state.agent_connections
        item["last_seen"] = request.app.state.agent_last_seen.get(installation_id)
    return items


@router.post("/api/v1/installations/{installation_id}/rotate")
async def rotate_installation_credential(
    installation_id: str, request: Request
):
    session = _session(request)
    _csrf(request, session)
    try:
        credential = request.app.state.installations.rotate_credential(
            installation_id, owner_user_id=session.user_id
        )
    except InstallationAccessError:
        raise HTTPException(
            status_code=404, detail="Installation not found."
        ) from None
    connection = request.app.state.agent_connections.pop(installation_id, None)
    if connection is not None:
        await connection.websocket.close(code=4401)
    return {
        "installation_id": credential.installation_id,
        "agent_token": credential.agent_token,
    }


@router.delete("/api/v1/installations/{installation_id}", status_code=204)
async def revoke_installation(installation_id: str, request: Request):
    session = _session(request)
    _csrf(request, session)
    try:
        request.app.state.installations.revoke(
            installation_id, owner_user_id=session.user_id
        )
    except InstallationAccessError:
        raise HTTPException(
            status_code=404, detail="Installation not found."
        ) from None
    connection = request.app.state.agent_connections.pop(installation_id, None)
    if connection is not None:
        await connection.websocket.close(code=4401)
    return Response(status_code=204)


@router.websocket("/api/v1/agent/{installation_id}")
async def agent_socket(websocket: WebSocket, installation_id: str):
    """Accept only registered agents and authenticate/replay-check every message."""
    authorization = websocket.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    registry = websocket.app.state.installations
    if (
        scheme.lower() != "bearer"
        or not token
        or not registry.authenticate(installation_id, token)
    ):
        await websocket.accept()
        await websocket.send_json({"type": "error", "detail": "Agent authentication failed."})
        await websocket.close(code=4401)
        return

    await websocket.accept()
    connection = AgentConnection(websocket, installation_id, token)
    websocket.app.state.agent_connections[installation_id] = connection
    try:
        while True:
            raw = await websocket.receive_text()
            if len(raw.encode("utf-8")) > 16_384:
                await websocket.send_json({"type": "error", "detail": "Message is too large."})
                await websocket.close(code=4400)
                return
            try:
                envelope = json.loads(raw)
                timestamp = envelope["timestamp"]
                nonce = envelope["nonce"]
                signature = envelope["signature"]
                payload_text = envelope["payload"]
                if not isinstance(payload_text, str):
                    raise ValueError("payload must be a string")
                payload = payload_text.encode("utf-8")
                body = json.loads(payload_text)
                if (
                    not isinstance(body, dict)
                    or body.get("installation_id") != installation_id
                    or body.get("protocol_version") != AGENT_PROTOCOL_VERSION
                    or body.get("type") not in {"heartbeat", "response"}
                ):
                    raise ValueError("unsupported agent message")
                verify_and_consume_agent_message(
                    token.encode("utf-8"),
                    installation_id,
                    timestamp,
                    nonce,
                    payload,
                    signature,
                    nonce_store=websocket.app.state.agent_nonces,
                    max_clock_skew_seconds=30,
                )
                if body["type"] == "heartbeat":
                    guild_ids = body.get("guild_ids", [])
                    websocket.app.state.installations.replace_agent_guilds(
                        installation_id, guild_ids=guild_ids
                    )
                elif not connection.deliver_response(body):
                    raise ValueError("unmatched agent response")
            except (KeyError, TypeError, ValueError, json.JSONDecodeError, AgentAuthenticationError):
                await connection.send_json({"type": "error", "detail": "Agent message rejected."})
                continue
            if body["type"] == "response":
                continue
            websocket.app.state.agent_last_seen[installation_id] = int(time.time())
            await connection.send_json({
                "type": "ack",
                "installation_id": installation_id,
                "server_time": int(time.time()),
            })
            connection.ready.set()
    except WebSocketDisconnect:
        pass
    finally:
        if websocket.app.state.agent_connections.get(installation_id) is connection:
            websocket.app.state.agent_connections.pop(installation_id, None)
