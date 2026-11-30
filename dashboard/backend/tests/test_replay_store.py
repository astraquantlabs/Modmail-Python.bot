"""Tests for persistent, atomic agent-message replay prevention."""

import pytest

from dashboard.backend.app.replay_store import SQLiteNonceStore


NONCE = "0123456789abcdef0123456789abcdef"


def test_nonce_can_only_be_consumed_once_per_installation(tmp_path):
    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    assert store.consume_nonce("installation-a", NONCE, expires_at=200, now=100) is True
    assert store.consume_nonce("installation-a", NONCE, expires_at=200, now=100) is False


def test_same_nonce_is_independent_between_installations(tmp_path):
    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    assert store.consume_nonce("installation-a", NONCE, expires_at=200, now=100) is True
    assert store.consume_nonce("installation-b", NONCE, expires_at=200, now=100) is True


def test_expired_nonce_is_removed_and_can_be_used_again(tmp_path):
    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    assert store.consume_nonce("installation-a", NONCE, expires_at=101, now=100) is True
    assert store.consume_nonce("installation-a", NONCE, expires_at=201, now=101) is True


def test_nonce_survives_store_recreation(tmp_path):
    database = tmp_path / "replay.sqlite3"
    first = SQLiteNonceStore(database)
    assert first.consume_nonce("installation-a", NONCE, expires_at=200, now=100) is True

    second = SQLiteNonceStore(database)
    assert second.consume_nonce("installation-a", NONCE, expires_at=200, now=100) is False


@pytest.mark.parametrize(
    "installation_id,nonce,expires_at",
    [
        ("", NONCE, 200),
        ("x" * 129, NONCE, 200),
        ("installation-a", "bad", 200),
        ("installation-a", NONCE.upper(), 200),
        ("installation-a", NONCE, 100),
    ],
)
def test_invalid_nonce_claims_are_rejected(tmp_path, installation_id, nonce, expires_at):
    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    with pytest.raises(ValueError):
        store.consume_nonce(installation_id, nonce, expires_at=expires_at, now=100)


def test_concurrent_duplicate_claims_are_accepted_exactly_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = SQLiteNonceStore(tmp_path / "replay.sqlite3")

    def consume(_):
        return store.consume_nonce(
            "installation-a", NONCE, expires_at=200, now=100,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(consume, range(16)))

    assert results.count(True) == 1
    assert results.count(False) == 15
