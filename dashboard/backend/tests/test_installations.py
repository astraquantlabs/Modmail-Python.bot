"""Tests for persistent installation registration and tenant scoping."""

import sqlite3

import pytest

from dashboard.backend.app.installations import (
    InstallationAccessError,
    SQLiteInstallationRegistry,
)


def test_registration_returns_one_time_credential_and_stores_only_hash(tmp_path):
    database = tmp_path / "control-plane.sqlite3"
    registry = SQLiteInstallationRegistry(database)

    installation = registry.register(owner_user_id="123456789012345678")

    assert installation.installation_id
    assert installation.agent_token
    assert registry.authenticate(installation.installation_id, installation.agent_token)
    with sqlite3.connect(database) as connection:
        stored = connection.execute(
            "SELECT token_hash FROM dashboard_installations WHERE installation_id = ?",
            (installation.installation_id,),
        ).fetchone()[0]
    assert stored != installation.agent_token
    assert len(stored) == 64


def test_rotation_invalidates_previous_agent_credential(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    initial = registry.register(owner_user_id="123456789012345678")

    rotated = registry.rotate_credential(
        initial.installation_id, owner_user_id="123456789012345678",
    )

    assert not registry.authenticate(initial.installation_id, initial.agent_token)
    assert registry.authenticate(initial.installation_id, rotated.agent_token)


def test_only_installation_owner_can_rotate_or_revoke(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    installation = registry.register(owner_user_id="123456789012345678")

    with pytest.raises(InstallationAccessError):
        registry.rotate_credential(
            installation.installation_id, owner_user_id="987654321098765432",
        )
    with pytest.raises(InstallationAccessError):
        registry.revoke(
            installation.installation_id, owner_user_id="987654321098765432",
        )


def test_revoked_installation_cannot_authenticate(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    installation = registry.register(owner_user_id="123456789012345678")

    registry.revoke(
        installation.installation_id, owner_user_id="123456789012345678",
    )

    assert not registry.authenticate(installation.installation_id, installation.agent_token)


def test_guild_access_is_scoped_to_registered_installation(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    first = registry.register(owner_user_id="123456789012345678")
    second = registry.register(owner_user_id="987654321098765432")

    registry.replace_guilds(
        first.installation_id, owner_user_id="123456789012345678",
        guild_ids=["111111111111111111", "222222222222222222"],
    )

    assert registry.can_access_guild(first.installation_id, "111111111111111111")
    assert not registry.can_access_guild(second.installation_id, "111111111111111111")
    assert not registry.can_access_guild(first.installation_id, "333333333333333333")


def test_guild_mapping_changes_require_installation_owner(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    installation = registry.register(owner_user_id="123456789012345678")

    with pytest.raises(InstallationAccessError):
        registry.replace_guilds(
            installation.installation_id, owner_user_id="987654321098765432",
            guild_ids=["111111111111111111"],
        )


def test_agent_reported_guilds_are_scoped_to_its_active_installation(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    installation = registry.register(owner_user_id="123456789012345678")

    registry.replace_agent_guilds(
        installation.installation_id,
        guild_ids=["111111111111111111", "222222222222222222"],
    )

    assert registry.can_access_guild(installation.installation_id, "111111111111111111")
    assert registry.installation_for_guild("222222222222222222") == installation.installation_id
    assert registry.installation_for_guild("333333333333333333") is None


def test_revoked_agent_cannot_refresh_its_guild_mapping(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "control-plane.sqlite3")
    installation = registry.register(owner_user_id="123456789012345678")
    registry.revoke(
        installation.installation_id, owner_user_id="123456789012345678"
    )

    with pytest.raises(InstallationAccessError):
        registry.replace_agent_guilds(
            installation.installation_id,
            guild_ids=["111111111111111111"],
        )
