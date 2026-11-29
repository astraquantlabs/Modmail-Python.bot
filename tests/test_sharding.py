from discord.ext import commands

import bot.core as core


def test_bot_uses_auto_sharded_client_with_single_shard_by_default(monkeypatch):
    monkeypatch.setattr(core, "SHARDING_ENABLED", False)
    bot = core.PyBot()
    try:
        assert isinstance(bot, commands.AutoShardedBot)
        assert bot.shard_count == 1
    finally:
        close_store = getattr(bot.store, "close", None)
        if close_store:
            close_store()


def test_bot_can_request_discord_recommended_shard_count(monkeypatch):
    monkeypatch.setattr(core, "SHARDING_ENABLED", True)
    bot = core.PyBot()
    try:
        assert isinstance(bot, commands.AutoShardedBot)
        assert bot.shard_count is None
    finally:
        close_store = getattr(bot.store, "close", None)
        if close_store:
            close_store()


def test_runtime_diagnostics_are_safe_before_gateway_login(monkeypatch):
    monkeypatch.setattr(core, "SHARDING_ENABLED", False)
    bot = core.PyBot()
    try:
        stats = bot.runtime_stats()
        assert stats["shard_count"] == 1
        assert stats["active_shards"] == 0
        assert stats["guild_count"] == 0
        assert stats["latency_ms"] is None
        assert stats["uptime_seconds"] >= 0
    finally:
        close_store = getattr(bot.store, "close", None)
        if close_store:
            close_store()
