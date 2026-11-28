from types import SimpleNamespace
from unittest.mock import Mock

from bot.cogs.modmail import thread_user


def test_persisted_thread_mapping_wins_over_editable_topic():
    settings = {"mm_threads": {"500": 123}}
    bot = SimpleNamespace(settings=lambda guild_id: settings, store=SimpleNamespace(save=Mock()))
    channel = SimpleNamespace(id=500, guild=SimpleNamespace(id=10), topic="modmail:999 | edited topic")

    assert thread_user(channel, bot) == 123
    bot.store.save.assert_not_called()


def test_legacy_topic_is_migrated_to_persistent_mapping():
    settings = {"mm_threads": {}}
    bot = SimpleNamespace(settings=lambda guild_id: settings, store=SimpleNamespace(save=Mock()))
    channel = SimpleNamespace(id=500, guild=SimpleNamespace(id=10), topic="modmail:123 | legacy thread")

    assert thread_user(channel, bot) == 123
    assert settings["mm_threads"]["500"] == 123
    bot.store.save.assert_called_once_with()
