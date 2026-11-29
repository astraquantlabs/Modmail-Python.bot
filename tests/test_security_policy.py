import copy

import pytest

from bot.services.security_policy import (
    DEFAULT_SECURITY_POLICY,
    evaluate_security_event,
    get_security_policy,
    is_trusted_actor,
    update_security_policy,
)


def test_default_policy_is_balanced_and_never_auto_bans():
    assert DEFAULT_SECURITY_POLICY == {
        "mode": "balanced",
        "nuke_threshold": 3,
        "nuke_window": 10,
        "trusted_users": [],
        "trusted_roles": [],
        "auto_ban": False,
        "containment_action": "none",
        "timeout_seconds": 600,
        "join_threshold": 8,
        "join_window": 15,
        "raid_duration": 600,
        "min_account_age_days": 7,
        "strike_window": 1800,
        "strike_steps": [[3, 600], [5, 3600], [8, 86400]],
    }


def test_get_policy_fills_defaults_without_mutating_guild_settings():
    settings = {"security": {"trusted_users": [123]}}
    original = copy.deepcopy(settings)

    policy = get_security_policy(settings)

    assert policy["mode"] == "balanced"
    assert policy["nuke_threshold"] == 3
    assert policy["trusted_users"] == [123]
    assert settings == original
    policy["trusted_users"].append(456)
    assert settings["security"]["trusted_users"] == [123]


def test_update_policy_changes_only_requested_settings():
    settings = {"security": {"trusted_users": [123]}}

    result = update_security_policy(settings, nuke_threshold=5, auto_ban=True)

    assert result["nuke_threshold"] == 5
    assert result["auto_ban"] is True
    assert result["trusted_users"] == [123]
    assert settings["security"]["nuke_threshold"] == 5


@pytest.mark.parametrize(
    "updates",
    [
        {"unknown_setting": True},
        {"mode": "aggressive"},
        {"mode": []},
        {"containment_action": []},
        {"nuke_threshold": 1},
        {"nuke_threshold": True},
        {"nuke_window": 0},
        {"trusted_users": [0]},
        {"trusted_roles": [123, 123]},
        {"auto_ban": 1},
        {"containment_action": "ban"},
        {"timeout_seconds": 30},
        {"join_threshold": 1},
        {"join_window": 2},
        {"raid_duration": 30},
        {"min_account_age_days": 0},
        {"strike_window": 0},
        {"strike_steps": [[3, 600], [3, 900]]},
        {"strike_steps": [[3, True]]},
    ],
)
def test_update_policy_rejects_invalid_values_without_partial_changes(updates):
    settings = {"security": {"nuke_threshold": 4}}
    original = copy.deepcopy(settings)

    with pytest.raises(ValueError):
        update_security_policy(settings, **updates)

    assert settings == original


def test_trusted_actor_matches_user_role_owner_and_bot_ids():
    policy = {
        **DEFAULT_SECURITY_POLICY,
        "trusted_users": [123],
        "trusted_roles": [456],
    }

    assert is_trusted_actor(123, [], policy)
    assert is_trusted_actor(999, [456], policy)
    assert is_trusted_actor(777, [], policy, owner_ids={777})
    assert is_trusted_actor(888, [], policy, guild_owner_id=888)
    assert is_trusted_actor(999, [], policy, bot_id=999)
    assert not is_trusted_actor(999, [111], policy)


def test_trusted_actor_does_not_coerce_string_identifiers():
    policy = {**DEFAULT_SECURITY_POLICY, "trusted_users": [123], "trusted_roles": [456]}

    assert not is_trusted_actor("123", ["456"], policy)


def test_unverified_or_trusted_actor_never_receives_automatic_action():
    policy = {**DEFAULT_SECURITY_POLICY, "auto_ban": True}

    unverified = evaluate_security_event(
        policy, 10, attribution_verified=False, high_confidence=True
    )
    trusted = evaluate_security_event(
        policy, 10, attribution_verified=True, actor_trusted=True, high_confidence=True
    )

    assert unverified["action"] == "ignore"
    assert trusted["action"] == "ignore"


def test_event_below_threshold_is_observed_without_enforcement():
    result = evaluate_security_event(
        DEFAULT_SECURITY_POLICY, 2, attribution_verified=True
    )

    assert result["action"] == "observe"


def test_monitor_mode_only_alerts_after_threshold():
    policy = {**DEFAULT_SECURITY_POLICY, "mode": "monitor"}

    result = evaluate_security_event(policy, 3, attribution_verified=True)

    assert result["action"] == "alert"


def test_balanced_default_alerts_instead_of_banning():
    result = evaluate_security_event(
        DEFAULT_SECURITY_POLICY, 3, attribution_verified=True, high_confidence=True
    )

    assert result["action"] == "alert"


def test_configured_timeout_containment_is_applied_only_after_threshold():
    policy = {**DEFAULT_SECURITY_POLICY, "containment_action": "timeout"}

    result = evaluate_security_event(policy, 3, attribution_verified=True)

    assert result["action"] == "contain"
    assert result["containment"] == "timeout"
    assert result["duration"] == 600


def test_automatic_ban_requires_explicit_opt_in_and_high_confidence():
    policy = {**DEFAULT_SECURITY_POLICY, "auto_ban": True}

    high_confidence = evaluate_security_event(
        policy, 3, attribution_verified=True, high_confidence=True
    )
    uncertain = evaluate_security_event(
        policy, 3, attribution_verified=True, high_confidence=False
    )

    assert high_confidence["action"] == "ban"
    assert uncertain["action"] == "alert"
