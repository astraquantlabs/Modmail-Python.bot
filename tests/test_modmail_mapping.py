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


def test_legacy_threads_are_migrated_with_one_store_write():
    from bot.cogs.modmail import Modmail

    settings = {"mm_threads": {}}
    store = SimpleNamespace(save=Mock())
    bot = SimpleNamespace(settings=lambda _guild_id: settings, store=store)
    guild = SimpleNamespace(id=10)
    first = SimpleNamespace(id=500, guild=guild, topic="modmail:123 | old")
    second = SimpleNamespace(id=501, guild=guild, topic="modmail:456 | old")
    category = SimpleNamespace(text_channels=[first, second])
    cog = Modmail(bot)
    cog.category = lambda _guild: category

    assert cog.find_thread(guild, 123) is first
    assert settings["mm_threads"] == {"500": 123, "501": 456}
    store.save.assert_called_once_with()


def test_legacy_thread_lookup_survives_store_save_failure():
    from bot.cogs.modmail import thread_user

    settings = {"mm_threads": {}}
    store = SimpleNamespace(save=Mock(side_effect=RuntimeError("storage unavailable")))
    bot = SimpleNamespace(settings=lambda _guild_id: settings, store=store)
    channel = SimpleNamespace(id=500, guild=SimpleNamespace(id=10), topic="modmail:123 | old")

    assert thread_user(channel, bot) == 123
    assert settings["mm_threads"]["500"] == 123
    assert bot._modmail_pending_store_save is True


def test_find_thread_retries_pending_store_save():
    from bot.cogs.modmail import Modmail

    settings = {"mm_threads": {"500": 123}}
    store = SimpleNamespace(save=Mock())
    bot = SimpleNamespace(settings=lambda _guild_id: settings, store=store,
                          _modmail_pending_store_save=True)
    guild = SimpleNamespace(id=10)
    channel = SimpleNamespace(id=500, guild=guild, topic="modmail:999 | changed")
    category = SimpleNamespace(text_channels=[channel])
    cog = Modmail(bot)
    cog.category = lambda _guild: category

    assert cog.find_thread(guild, 123) is channel
    store.save.assert_called_once_with()
    assert bot._modmail_pending_store_save is False
