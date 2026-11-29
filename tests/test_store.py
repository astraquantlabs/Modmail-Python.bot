import json

from bot.store import Store


def test_store_save_round_trips_existing_data(tmp_path):
    path = tmp_path / "data.json"
    store = Store(path)
    store.d["cases"].append({"id": 1, "reason": "test"})

    store.save()

    assert json.loads(path.read_text(encoding="utf-8"))["cases"] == [
        {"id": 1, "reason": "test"}
    ]
    assert not list(tmp_path.glob("*.tmp"))


def test_store_preserves_corrupt_file_instead_of_overwriting_it(tmp_path):
    path = tmp_path / "data.json"
    original = '{"cases": [ this is not valid JSON'
    path.write_text(original, encoding="utf-8")

    store = Store(path)
    backups = list(tmp_path.glob("data.json.corrupt-*"))

    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original
    assert not path.exists()

    store.d["cases"].append({"id": 1})
    store.save()
    assert json.loads(path.read_text(encoding="utf-8"))["cases"] == [{"id": 1}]
    assert backups[0].read_text(encoding="utf-8") == original


def test_store_rejects_non_object_json_and_preserves_it(tmp_path):
    path = tmp_path / "data.json"
    path.write_text('["unexpected", "list"]', encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == '["unexpected", "list"]'


def test_store_preserves_data_with_invalid_known_collection_type(tmp_path):
    path = tmp_path / "data.json"
    original = json.dumps({"settings": [], "cases": [], "reminders": [], "jail": {},
                           "mm_blocked": [], "afk": {}, "giveaways": {}})
    path.write_text(original, encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original
    assert not path.exists()


def test_guild_defaults_are_independent_between_servers(tmp_path):
    store = Store(tmp_path / "data.json")

    first = store.guild(100)
    second = store.guild(200)
    first["words"].append("example")
    first["automod"]["links"] = False

    assert second["words"] == []
    assert second["automod"]["links"] is True


def test_store_preserves_data_with_invalid_per_guild_settings(tmp_path):
    path = tmp_path / "data.json"
    original = json.dumps({"settings": {"42": {"automod": []}}})
    path.write_text(original, encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original


def test_store_refuses_to_overwrite_corrupt_file_when_backup_fails(tmp_path, monkeypatch):
    from pathlib import Path
    import pytest

    path = tmp_path / "data.json"
    original = "not json"
    path.write_text(original, encoding="utf-8")

    def fail_replace(self, target):
        raise OSError("simulated filesystem failure")

    monkeypatch.setattr(Path, "replace", fail_replace)
    store = Store(path)

    with pytest.raises(RuntimeError, match="refusing to overwrite unreadable data file"):
        store.save()
    assert path.read_text(encoding="utf-8") == original

def test_legacy_single_file_settings_are_migrated_without_losing_values(tmp_path):
    path = tmp_path / "data.json"
    path.write_text(json.dumps({
        "staff_role": {"42": 123},
        "modmail": {"guild": 42, "category": 456, "log": 789},
        "sub_roles": {"42": [321]},
    }), encoding="utf-8")

    store = Store(path)
    settings = store.guild(42)

    assert settings["staff_role"] == 123
    assert settings["mm_category"] == 456
    assert settings["mm_log"] == 789
    assert settings["subs"] == [321]
    assert json.loads(path.read_text(encoding="utf-8"))["settings"]["42"]["mm_category"] == 456


def test_starboard_defaults_are_safe_and_independent_between_servers(tmp_path):
    store = Store(tmp_path / "data.json")
    first = store.guild(100)
    second = store.guild(200)
    first["starboard_posts"]["123"] = 456
    assert first["starboard_channel"] is None
    assert first["starboard_emoji"] == "⭐"
    assert first["starboard_threshold"] == 3
    assert second["starboard_posts"] == {}


def test_store_preserves_invalid_starboard_settings(tmp_path):
    path = tmp_path / "data.json"
    original = json.dumps({"settings": {"42": {"starboard_threshold": "three"}}})
    path.write_text(original, encoding="utf-8")
    Store(path)
    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original


def test_new_community_settings_have_independent_defaults(tmp_path):
    store = Store(tmp_path / "data.json")
    first = store.guild(100)
    second = store.guild(200)

    first["self_roles"].append(123)

    assert first["suggestion_channel"] is None
    assert second["self_roles"] == []


def test_store_rejects_boolean_and_out_of_range_starboard_thresholds(tmp_path):
    for index, threshold in enumerate((True, 0, 51)):
        path = tmp_path / f"invalid-{index}.json"
        original = json.dumps({"settings": {"42": {"starboard_threshold": threshold}}})
        path.write_text(original, encoding="utf-8")

        Store(path)

        backups = list(tmp_path.glob(f"{path.name}.corrupt-*"))
        assert len(backups) == 1
        assert backups[0].read_text(encoding="utf-8") == original


def test_store_rejects_boolean_channel_ids(tmp_path):
    path = tmp_path / "invalid-channel.json"
    original = json.dumps({"settings": {"42": {"starboard_channel": True}}})
    path.write_text(original, encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("invalid-channel.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original


def test_guild_initialization_is_safe_for_concurrent_callers(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = Store(tmp_path / "data.json")
    with ThreadPoolExecutor(max_workers=12) as pool:
        settings = list(pool.map(store.guild, [42] * 100))

    assert all(item is settings[0] for item in settings)
    assert settings[0]["automod"]["links"] is True
    assert settings[0]["self_roles"] == []


def test_staff_permission_defaults_are_independent_per_guild(tmp_path):
    store = Store(tmp_path / "data.json")
    first = store.guild(1)
    second = store.guild(2)

    first["staff_permissions"]["moderation"] = [123]

    assert second["staff_permissions"] == {}


def test_store_preserves_invalid_staff_permission_role_ids(tmp_path):
    for index, role_ids in enumerate(([0], [-1], [True], ["123"], [123, 123])):
        path = tmp_path / f"invalid-staff-{index}.json"
        original = json.dumps({
            "settings": {"42": {"staff_permissions": {"moderation": role_ids}}}
        })
        path.write_text(original, encoding="utf-8")

        Store(path)

        backups = list(tmp_path.glob(f"{path.name}.corrupt-*"))
        assert len(backups) == 1
        assert backups[0].read_text(encoding="utf-8") == original



def test_security_policy_defaults_are_balanced_and_independent_per_guild(tmp_path):
    store = Store(tmp_path / "data.json")

    first = store.guild(100)
    second = store.guild(200)

    assert first["security"]["mode"] == "balanced"
    assert first["security"]["nuke_threshold"] == 3
    assert first["security"]["auto_ban"] is False
    first["security"]["trusted_users"].append(123)

    assert second["security"]["trusted_users"] == []


def test_store_preserves_invalid_security_policy_instead_of_loading_it(tmp_path):
    path = tmp_path / "data.json"
    original = json.dumps({
        "settings": {"42": {"security": {"nuke_threshold": 1}}}
    })
    path.write_text(original, encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original
    assert not path.exists()


def test_store_initializes_persistent_security_event_history(tmp_path):
    store = Store(tmp_path / "data.json")

    assert store.d["security_events"] == []
    store.d["security_events"].append({"guild": 42, "action": "channel_delete"})
    store.save()

    reopened = Store(tmp_path / "data.json")
    assert reopened.d["security_events"] == [{"guild": 42, "action": "channel_delete"}]


def test_store_rejects_invalid_security_event_collection(tmp_path):
    path = tmp_path / "data.json"
    original = json.dumps({"security_events": {}})
    path.write_text(original, encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original



def test_store_preserves_malformed_security_event_records(tmp_path):
    path = tmp_path / "data.json"
    original = json.dumps({"security_events": [{"guild": "42", "action": "channel_delete"}]})
    path.write_text(original, encoding="utf-8")

    Store(path)

    backups = list(tmp_path.glob("data.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original


def test_json_store_creates_backup_and_prunes_old_backups(tmp_path):
    from datetime import datetime, timedelta
    import os

    path = tmp_path / "data.json"
    path.write_text(json.dumps({"cases": [{"id": 1}]}), encoding="utf-8")
    store = Store(path)
    backup = store.backup(keep=2)

    assert backup.is_file()
    assert json.loads(backup.read_text(encoding="utf-8"))["cases"] == [{"id": 1}]
    assert store.integrity_check() is True

    old = tmp_path / "data.json.backup-20000101T000000000000"
    old.write_text("old", encoding="utf-8")
    store.backup(keep=1)
    backups = sorted(tmp_path.glob("data.json.backup-*"))
    assert len(backups) == 1


def test_json_store_rejects_invalid_backup_retention(tmp_path):
    import pytest

    store = Store(tmp_path / "data.json")
    with pytest.raises(ValueError, match="keep"):
        store.backup(keep=0)


def test_json_store_skips_disk_write_when_state_is_unchanged(tmp_path, monkeypatch):
    import bot.store as store_module

    path = tmp_path / "data.json"
    store = Store(path)
    store.d["cases"].append({"id": 1})
    store.save()

    def unexpected_write(*args, **kwargs):
        raise AssertionError("unchanged state should not create a temporary file")

    monkeypatch.setattr(store_module.tempfile, "mkstemp", unexpected_write)
    store.save()


def test_json_store_reports_storage_statistics(tmp_path):
    store = Store(tmp_path / "data.json")
    store.guild(42)
    store.d["cases"].append({"id": 1})
    store.save()

    stats = store.stats()
    assert stats["backend"] == "json"
    assert stats["guilds"] == 1
    assert stats["collections"]["cases"] == 1
    assert stats["size_bytes"] > 0
