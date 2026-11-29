import json
import sqlite3

import pytest

from bot.sqlite_store import SQLiteStore


def test_sqlite_store_round_trips_state_across_restarts(tmp_path):
    path = tmp_path / "bot.sqlite3"
    store = SQLiteStore(path)
    store.d["cases"].append({"id": 1, "guild": 42, "reason": "test"})
    store.guild(42)["starboard_channel"] = 123
    store.save()
    store.close()

    reopened = SQLiteStore(path)
    assert reopened.d["cases"] == [{"id": 1, "guild": 42, "reason": "test"}]
    assert reopened.guild(42)["starboard_channel"] == 123
    reopened.close()


def test_sqlite_store_imports_existing_json_without_deleting_it(tmp_path):
    legacy_path = tmp_path / "data.json"
    database_path = tmp_path / "bot.sqlite3"
    legacy = {
        "settings": {"42": {"staff_role": 123}},
        "cases": [{"id": 7, "guild": 42, "user": 9}],
        "reminders": [],
        "jail": {},
        "mm_blocked": [],
        "afk": {},
        "giveaways": {},
    }
    original = json.dumps(legacy)
    legacy_path.write_text(original, encoding="utf-8")

    store = SQLiteStore(database_path, legacy_path=legacy_path)

    assert store.d["cases"] == legacy["cases"]
    assert store.guild(42)["staff_role"] == 123
    assert legacy_path.read_text(encoding="utf-8") == original
    store.close()

    reopened = SQLiteStore(database_path, legacy_path=legacy_path)
    assert reopened.d["cases"] == legacy["cases"]
    reopened.close()


def test_sqlite_store_rejects_corrupt_database_payload_without_overwriting(tmp_path):
    path = tmp_path / "bot.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE bot_state (id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL)"
    )
    original = "{ definitely not json"
    connection.execute("INSERT INTO bot_state (id, payload) VALUES (1, ?)", (original,))
    connection.commit()
    connection.close()

    with pytest.raises(ValueError, match="invalid SQLite state payload"):
        SQLiteStore(path)

    connection = sqlite3.connect(path)
    stored = connection.execute("SELECT payload FROM bot_state WHERE id = 1").fetchone()[0]
    connection.close()
    assert stored == original


def test_sqlite_store_uses_independent_guild_defaults(tmp_path):
    store = SQLiteStore(tmp_path / "bot.sqlite3")
    first = store.guild(100)
    second = store.guild(200)

    first["words"].append("example")
    first["automod"]["links"] = False

    assert second["words"] == []
    assert second["automod"]["links"] is True
    store.close()


def test_sqlite_store_uses_wal_journal_mode(tmp_path):
    store = SQLiteStore(tmp_path / "bot.sqlite3")
    mode = store._connection.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
    store.close()

def test_sqlite_store_imports_legacy_single_file_format_without_changing_json(tmp_path):
    legacy_path = tmp_path / "legacy.json"
    database_path = tmp_path / "bot.sqlite3"
    original = json.dumps({
        "staff_role": {"42": 123},
        "modmail": {"guild": 42, "category": 456, "log": 789},
        "sub_roles": {"42": [321]},
    })
    legacy_path.write_text(original, encoding="utf-8")

    store = SQLiteStore(database_path, legacy_path=legacy_path)

    settings = store.guild(42)
    assert settings["staff_role"] == 123
    assert settings["mm_category"] == 456
    assert settings["mm_log"] == 789
    assert settings["subs"] == [321]
    assert legacy_path.read_text(encoding="utf-8") == original
    store.close()



def test_sqlite_store_persists_security_policy_settings_across_restarts(tmp_path):
    path = tmp_path / "bot.sqlite3"
    store = SQLiteStore(path)
    store.guild(42)["security"].update({
        "nuke_threshold": 5,
        "trusted_users": [123],
    })
    store.save()
    store.close()

    reopened = SQLiteStore(path)
    policy = reopened.guild(42)["security"]
    assert policy["nuke_threshold"] == 5
    assert policy["trusted_users"] == [123]
    assert policy["auto_ban"] is False
    reopened.close()


def test_sqlite_store_persists_security_event_history(tmp_path):
    path = tmp_path / "bot.sqlite3"
    store = SQLiteStore(path)
    store.d["security_events"].append({
        "guild": 42,
        "action": "channel_delete",
        "outcome": "alert",
    })
    store.save()
    store.close()

    reopened = SQLiteStore(path)
    assert reopened.d["security_events"] == [{
        "guild": 42,
        "action": "channel_delete",
        "outcome": "alert",
    }]
    reopened.close()
