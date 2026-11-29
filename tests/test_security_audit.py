import pytest

from bot.services.security_audit import recent_security_events, record_security_event


class FakeStore:
    def __init__(self):
        self.d = {"security_events": []}
        self.saves = 0

    def save(self):
        self.saves += 1


def test_record_security_event_persists_a_guild_scoped_event():
    store = FakeStore()

    event = record_security_event(
        store,
        42,
        "channel_delete",
        actor_id=123,
        target_id=456,
        outcome="alert",
        details="Threshold reached",
        timestamp=100,
    )

    assert event == {
        "guild": 42,
        "actor": 123,
        "action": "channel_delete",
        "target": 456,
        "outcome": "alert",
        "details": "Threshold reached",
        "at": 100,
    }
    assert store.d["security_events"] == [event]
    assert store.saves == 1


def test_record_security_event_bounds_history_to_latest_one_thousand():
    store = FakeStore()
    store.d["security_events"] = [{"guild": 42, "at": index} for index in range(1000)]

    record_security_event(store, 42, "role_delete", outcome="alert", timestamp=1000)

    assert len(store.d["security_events"]) == 1000
    assert store.d["security_events"][0]["at"] == 1
    assert store.d["security_events"][-1]["at"] == 1000


def test_recent_security_events_returns_newest_first_for_one_guild():
    store = FakeStore()
    store.d["security_events"] = [
        {"guild": 42, "at": 10, "action": "channel_delete"},
        {"guild": 7, "at": 20, "action": "role_delete"},
        {"guild": 42, "at": 30, "action": "member_ban"},
    ]

    events = recent_security_events(store, 42, limit=1)

    assert len(events) == 1
    assert events[0]["at"] == 30


@pytest.mark.parametrize("limit", [0, 51, True])
def test_recent_security_events_rejects_invalid_limits(limit):
    store = FakeStore()

    with pytest.raises(ValueError):
        recent_security_events(store, 42, limit=limit)



def test_security_event_retention_is_bounded_per_guild_without_erasing_other_guilds():
    store = FakeStore()
    store.d["security_events"] = (
        [{"guild": 42, "at": index} for index in range(1000)]
        + [{"guild": 7, "at": 1, "action": "role_delete"}]
    )

    record_security_event(store, 42, "channel_delete", outcome="alert", timestamp=1001)

    guild_42 = [event for event in store.d["security_events"] if event.get("guild") == 42]
    guild_7 = [event for event in store.d["security_events"] if event.get("guild") == 7]
    assert len(guild_42) == 1000
    assert guild_42[0]["at"] == 1
    assert len(guild_7) == 1
