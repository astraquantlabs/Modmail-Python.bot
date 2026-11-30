"""Authenticated installation management and bot-agent WebSocket transport."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from .agent_protocol import AgentAuthenticationError, verify_and_consume_agent_message
from .installations import InstallationAccessError
from .security.csrf import verify_csrf_token

router = APIRouter()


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
    websocket.app.state.agent_connections[installation_id] = websocket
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
                    or body.get("type") != "heartbeat"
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
                guild_ids = body.get("guild_ids", [])
                websocket.app.state.installations.replace_agent_guilds(
                    installation_id, guild_ids=guild_ids
                )
            except (KeyError, TypeError, ValueError, json.JSONDecodeError, AgentAuthenticationError):
                await websocket.send_json({"type": "error", "detail": "Agent message rejected."})
                continue
            websocket.app.state.agent_last_seen[installation_id] = int(time.time())
            await websocket.send_json({
                "type": "ack",
                "installation_id": installation_id,
                "server_time": int(time.time()),
            })
    except WebSocketDisconnect:
        pass
    finally:
        if websocket.app.state.agent_connections.get(installation_id) is websocket:
            websocket.app.state.agent_connections.pop(installation_id, None)
