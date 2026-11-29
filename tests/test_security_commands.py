from bot.cogs.security import (
    Security,
    build_security_logs_embed,
    build_security_status_embed,
    can_enable_auto_ban,
    simulate_security_policy,
)
from bot.services.security_policy import DEFAULT_SECURITY_POLICY


def test_security_status_embed_exposes_balanced_policy_and_raid_settings():
    embed = build_security_status_embed(DEFAULT_SECURITY_POLICY)

    assert embed.title == "Security Status"
    fields = {field.name: field.value for field in embed.fields}
    assert "Balanced" in fields["Protection mode"]
    assert "3 events / 10 seconds" in fields["Anti-nuke"]
    assert "8 joins / 15 seconds" in fields["Raid protection"]
    assert "Disabled by default" in fields["Automatic bans"]


def test_security_logs_embed_displays_event_action_and_outcome():
    embed = build_security_logs_embed([{
        "at": 100,
        "action": "channel_delete",
        "outcome": "alert",
        "actor": 123,
        "target": 456,
        "details": "Threshold reached",
    }])

    assert embed.title == "Recent Security Events"
    assert "channel_delete" in embed.description
    assert "alert" in embed.description
    assert "123" in embed.description


def test_security_simulation_returns_a_decision_without_executing_actions():
    policy = {**DEFAULT_SECURITY_POLICY, "auto_ban": True}

    result = simulate_security_policy(policy)

    assert result["action"] == "ban"
    assert result["reason"] == "explicit_high_confidence_opt_in"


def test_security_cog_registers_expected_command_groups():
    root = Security.security

    assert root.get_command("status") is not None
    assert root.get_command("mode") is not None
    assert root.get_command("threshold") is not None
    assert root.get_command("trusted") is not None
    assert root.get_command("policy") is not None
    assert root.get_command("logs") is not None
    assert root.get_command("test") is not None


def test_only_the_server_owner_can_enable_automatic_bans():
    assert can_enable_auto_ban(42, 42)
    assert not can_enable_auto_ban(43, 42)
