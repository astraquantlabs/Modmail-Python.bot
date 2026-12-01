"""PostgreSQL integration tests for horizontally shared dashboard persistence.

CI supplies DASHBOARD_TEST_DATABASE_URL via its PostgreSQL service. Developers
without a local PostgreSQL instance can run the rest of the dashboard suite.
"""

import os
import uuid

import pytest

from dashboard.backend.app.postgres_store import (
    PostgresInstallationRegistry,
    PostgresNonceStore,
    PostgresOAuthStateStore,
    PostgresSessionStore,
)


DATABASE_URL = os.getenv("DASHBOARD_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="DASHBOARD_TEST_DATABASE_URL is not configured",
)


@pytest.fixture
def namespace():
    return "t" + uuid.uuid4().hex[:20]


def test_postgres_nonce_claim_is_atomic_and_scoped(namespace):
    store = PostgresNonceStore(DATABASE_URL, table_prefix=namespace)
    nonce = "0123456789abcdef0123456789abcdef"

    assert store.consume_nonce("installation-a", nonce, expires_at=2_000_000_000, now=1_900_000_000)
    assert not store.consume_nonce("installation-a", nonce, expires_at=2_000_000_000, now=1_900_000_000)
    assert store.consume_nonce("installation-b", nonce, expires_at=2_000_000_000, now=1_900_000_000)


def test_postgres_oauth_state_is_digest_only_and_single_use(namespace):
    store = PostgresOAuthStateStore(DATABASE_URL, table_prefix=namespace)
    state = store.issue()

    with store._connect() as connection:
        row = connection.execute(
            f"SELECT state_digest FROM {namespace}_oauth_states"
        ).fetchone()
    assert row[0] != state
    assert store.consume(state) is True
    assert store.consume(state) is False


def test_postgres_installation_credentials_and_guild_scope(namespace):
    registry = PostgresInstallationRegistry(DATABASE_URL, table_prefix=namespace)
    first = registry.register(owner_user_id="123456789012345678")
    second = registry.register(owner_user_id="987654321098765432")

    assert registry.authenticate(first.installation_id, first.agent_token)
    registry.replace_agent_guilds(first.installation_id, guild_ids=["111111111111111111"])
    assert registry.can_access_guild(first.installation_id, "111111111111111111")
    assert not registry.can_access_guild(second.installation_id, "111111111111111111")

    rotated = registry.rotate_credential(first.installation_id, owner_user_id="123456789012345678")
    assert not registry.authenticate(first.installation_id, first.agent_token)
    assert registry.authenticate(first.installation_id, rotated.agent_token)

    registry.revoke(first.installation_id, owner_user_id="123456789012345678")
    assert not registry.authenticate(first.installation_id, rotated.agent_token)


def test_postgres_ambiguous_guild_mapping_is_not_guessed(namespace):
    registry = PostgresInstallationRegistry(DATABASE_URL, table_prefix=namespace)
    first = registry.register(owner_user_id="123456789012345678")
    second = registry.register(owner_user_id="987654321098765432")

    registry.replace_agent_guilds(first.installation_id, guild_ids=["111111111111111111"])
    registry.replace_agent_guilds(second.installation_id, guild_ids=["111111111111111111"])

    assert registry.installation_for_guild("111111111111111111") is None


def test_postgres_sessions_survive_recreation_and_encrypt_oauth_token(namespace):
    store = PostgresSessionStore(
        DATABASE_URL,
        table_prefix=namespace,
        session_secret="s" * 48,
        csrf_secret="c" * 48,
    )
    session_id, created = store.create(
        "123456789012345678",
        access_token="private-discord-oauth-token",
        username="Test",
    )

    with store._connect() as connection:
        row = connection.execute(
            f"SELECT access_token_ciphertext FROM {namespace}_sessions WHERE session_id = %s",
            (session_id,),
        ).fetchone()
    assert b"private-discord-oauth-token" not in bytes(row[0])

    restored = PostgresSessionStore(
        DATABASE_URL,
        table_prefix=namespace,
        session_secret="s" * 48,
        csrf_secret="c" * 48,
    ).get(session_id)
    assert restored is not None
    assert restored.user_id == created.user_id
    assert restored.access_token == "private-discord-oauth-token"
    assert restored.csrf_token == created.csrf_token
