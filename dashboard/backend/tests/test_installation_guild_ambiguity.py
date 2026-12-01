"""Regression coverage for ambiguous guild-to-agent routing."""

from dashboard.backend.app.installations import SQLiteInstallationRegistry


def test_duplicate_guild_reports_are_not_resolved_to_an_arbitrary_installation(tmp_path):
    registry = SQLiteInstallationRegistry(tmp_path / "registry.sqlite3")
    first = registry.register(owner_user_id="123456789012345678")
    second = registry.register(owner_user_id="987654321098765432")

    registry.replace_agent_guilds(first.installation_id, guild_ids=["111111111111111111"])
    registry.replace_agent_guilds(second.installation_id, guild_ids=["111111111111111111"])

    assert registry.installation_for_guild("111111111111111111") is None
