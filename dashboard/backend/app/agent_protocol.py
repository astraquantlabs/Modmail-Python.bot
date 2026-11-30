"""Authentication primitives for bot-initiated dashboard control-plane messages.

The WebSocket transport must call these helpers before accepting an agent message.
Replay prevention is a separate responsibility of the connection registry: a valid
nonce must be atomically recorded per installation for the full clock-skew window.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import time


_NONCE_RE = re.compile(r"^[0-9a-f]{32}$")
_SIGNATURE_RE = re.compile(r"^[0-9a-f]{64}$")
_MIN_SECRET_BYTES = 32


class AgentAuthenticationError(ValueError):
    """Raised when an agent message fails authentication checks."""


def _validate_inputs(secret: bytes, timestamp: int, nonce: str) -> None:
    if not isinstance(secret, bytes) or len(secret) < _MIN_SECRET_BYTES:
        raise AgentAuthenticationError("Agent shared secret must contain at least 32 bytes.")
    if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp <= 0:
        raise AgentAuthenticationError("Agent message timestamp is invalid.")
    if not isinstance(nonce, str) or not _NONCE_RE.fullmatch(nonce):
        raise AgentAuthenticationError("Agent message nonce must be 32 lowercase hexadecimal characters.")


def _signed_bytes(timestamp: int, nonce: str, payload: bytes) -> bytes:
    if not isinstance(payload, bytes):
        raise AgentAuthenticationError("Agent message payload must be bytes.")
    return str(timestamp).encode("ascii") + b"\\n" + nonce.encode("ascii") + b"\\n" + payload


def sign_agent_message(secret: bytes, timestamp: int, nonce: str, payload: bytes) -> str:
    """Return a SHA-256 HMAC for one timestamped, nonce-bearing message."""
    _validate_inputs(secret, timestamp, nonce)
    message = _signed_bytes(timestamp, nonce, payload)
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_agent_message(
    secret: bytes,
    timestamp: int,
    nonce: str,
    payload: bytes,
    signature: str,
    *,
    now: int | None = None,
    max_clock_skew_seconds: int = 30,
) -> None:
    """Validate message freshness and HMAC; replay storage must be checked separately."""
    _validate_inputs(secret, timestamp, nonce)
    if isinstance(max_clock_skew_seconds, bool) or not isinstance(max_clock_skew_seconds, int) or max_clock_skew_seconds < 1:
        raise AgentAuthenticationError("Agent message clock-skew limit is invalid.")
    current_time = int(time.time()) if now is None else now
    if isinstance(current_time, bool) or not isinstance(current_time, int):
        raise AgentAuthenticationError("Current time is invalid.")
    if abs(current_time - timestamp) > max_clock_skew_seconds:
        raise AgentAuthenticationError("Agent message timestamp is outside the allowed clock-skew window.")
    if not isinstance(signature, str) or not _SIGNATURE_RE.fullmatch(signature):
        raise AgentAuthenticationError("Agent message signature is malformed.")
    expected = sign_agent_message(secret, timestamp, nonce, payload)
    if not hmac.compare_digest(expected, signature):
        raise AgentAuthenticationError("Agent message signature is invalid.")
