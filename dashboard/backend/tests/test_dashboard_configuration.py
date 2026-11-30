import pytest

from dashboard.backend.app.configuration import (
    ConfigurationUpdateError,
    get_configuration_history,
    validate_automod_update,
)


def test_automod_update_accepts_only_known_boolean_features():
    assert validate_automod_update({"automod": {"spam": False, "links": True}}) == {
        "spam": False, "links": True
    }


@pytest.mark.parametrize("payload", [
    {},
    {"staff_role": 123},
    {"automod": {}},
    {"automod": {"unknown_feature": True}},
    {"automod": {"spam": "false"}},
    {"automod": {"spam": 0}},
    {"automod": {"spam": False}, "security": {"enabled": False}},
])
def test_automod_update_rejects_unknown_or_malformed_fields(payload):
    with pytest.raises(ConfigurationUpdateError):
        validate_automod_update(payload)


def test_configuration_history_is_scoped_and_limited():
    class Store:
        d = {"dashboard_config_history": [
            {"guild_id": 10, "actor_id": "1", "changed_fields": ["automod.spam"]},
            {"guild_id": 20, "actor_id": "2", "changed_fields": ["automod.links"]},
            {"guild_id": 10, "actor_id": "3", "changed_fields": ["automod.links"]},
        ]}

    assert [event["actor_id"] for event in get_configuration_history(Store(), 10)] == ["3", "1"]
    with pytest.raises(ConfigurationUpdateError):
        get_configuration_history(Store(), 10, limit=101)


def test_configuration_history_does_not_return_mutable_storage_references():
    class Store:
        d = {"dashboard_config_history": [
            {"guild_id": 10, "changed_fields": ["automod.spam"]},
        ]}

    result = get_configuration_history(Store(), 10)
    result[0]["changed_fields"].append("secret")
    assert Store.d["dashboard_config_history"][0]["changed_fields"] == ["automod.spam"]
