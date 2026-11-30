"""Tests for authenticated outbound bot-agent protocol primitives."""
import time

import pytest

from dashboard.backend.app.agent_protocol import (
    AgentAuthenticationError,
    sign_agent_message,
    verify_agent_message,
    AgentReplayError,
    verify_and_consume_agent_message,
)


def test_valid_signed_message_is_accepted():
    secret = b"a" * 32
    payload = b'{"type":"hello","installation_id":"inst_123"}'
    timestamp = int(time.time())
    nonce = "0123456789abcdef0123456789abcdef"
    signature = sign_agent_message(secret, timestamp, nonce, payload)

    verify_agent_message(
        secret, timestamp, nonce, payload, signature,
        now=timestamp, max_clock_skew_seconds=30,
    )


@pytest.mark.parametrize(
    "changed",
    [
        {"timestamp": 1_700_000_000},
        {"nonce": "fedcba9876543210fedcba9876543210"},
        {"payload": b'{"type":"hello","installation_id":"other"}'},
    ],
)
def test_modified_message_is_rejected(changed):
    secret = b"b" * 32
    timestamp = int(time.time())
    nonce = "0123456789abcdef0123456789abcdef"
    payload = b'{"type":"hello","installation_id":"inst_123"}'
    signature = sign_agent_message(secret, timestamp, nonce, payload)
    values = {
        "timestamp": timestamp,
        "nonce": nonce,
        "payload": payload,
    }
    values.update(changed)

    with pytest.raises(AgentAuthenticationError):
        verify_agent_message(
            secret, values["timestamp"], values["nonce"], values["payload"],
            signature, now=timestamp, max_clock_skew_seconds=30,
        )


def test_expired_message_is_rejected():
    secret = b"c" * 32
    timestamp = 1_700_000_000
    nonce = "0123456789abcdef0123456789abcdef"
    payload = b'{}'
    signature = sign_agent_message(secret, timestamp, nonce, payload)

    with pytest.raises(AgentAuthenticationError, match="timestamp"):
        verify_agent_message(
            secret, timestamp, nonce, payload, signature,
            now=timestamp + 31, max_clock_skew_seconds=30,
        )


@pytest.mark.parametrize("nonce", ["", "short", "z" * 32, "0123456789abcdef0123456789abcde"])
def test_invalid_nonce_is_rejected(nonce):
    with pytest.raises(AgentAuthenticationError, match="nonce"):
        verify_agent_message(
            b"d" * 32, int(time.time()), nonce, b"{}",
            "0" * 64, max_clock_skew_seconds=30,
        )


def test_short_shared_secret_is_rejected():
    with pytest.raises(AgentAuthenticationError, match="secret"):
        sign_agent_message(b"short", int(time.time()), "0" * 32, b"{}")


def test_signature_uses_newline_delimited_message_framing():
    import hashlib
    import hmac

    secret = b"f" * 32
    timestamp = 1234567890
    nonce = "0123456789abcdef0123456789abcdef"
    payload = b"{}"
    expected = hmac.new(
        secret,
        str(timestamp).encode("ascii") + b"\\n" + nonce.encode("ascii") + b"\\n" + payload,
        hashlib.sha256,
    ).hexdigest()

    assert sign_agent_message(secret, timestamp, nonce, payload) == expected


def test_authenticated_message_nonce_is_consumed_once(tmp_path):
    from dashboard.backend.app.agent_protocol import (
        AgentReplayError,
        verify_and_consume_agent_message,
    )
    from dashboard.backend.app.replay_store import SQLiteNonceStore

    secret = b"g" * 32
    timestamp = 1_700_000_000
    nonce = "abcdef0123456789abcdef0123456789"
    payload = b'{"type":"heartbeat"}'
    signature = sign_agent_message(secret, timestamp, nonce, payload)
    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    verify_and_consume_agent_message(
        secret, "installation-a", timestamp, nonce, payload, signature,
        nonce_store=store, now=timestamp, max_clock_skew_seconds=30,
    )
    with pytest.raises(AgentReplayError, match="replay"):
        verify_and_consume_agent_message(
            secret, "installation-a", timestamp, nonce, payload, signature,
            nonce_store=store, now=timestamp, max_clock_skew_seconds=30,
        )


def test_invalid_signature_does_not_consume_nonce(tmp_path):
    from dashboard.backend.app.agent_protocol import verify_and_consume_agent_message
    from dashboard.backend.app.replay_store import SQLiteNonceStore

    secret = b"h" * 32
    timestamp = 1_700_000_000
    nonce = "abcdef0123456789abcdef0123456789"
    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    with pytest.raises(AgentAuthenticationError):
        verify_and_consume_agent_message(
            secret, "installation-a", timestamp, nonce, b"{}", "0" * 64,
            nonce_store=store, now=timestamp, max_clock_skew_seconds=30,
        )
    assert store.consume_nonce(
        "installation-a", nonce, expires_at=timestamp + 31, now=timestamp,
    ) is True
