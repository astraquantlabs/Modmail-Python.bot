import asyncio
import logging
from types import SimpleNamespace

import discord

import bot.core as core


def make_bot(monkeypatch):
    monkeypatch.setattr(core, "SHARDING_ENABLED", False)
    return core.PyBot()


def test_health_snapshot_contains_gateway_and_storage_status(monkeypatch):
    bot = make_bot(monkeypatch)
    try:
        health = bot.health_snapshot()
        assert health["status"] == "starting"
        assert health["shard_count"] == 1
        assert health["active_shards"] == 0
        assert health["storage"]["backend"] in {"json", "sqlite"}
        assert "size_bytes" in health["storage"]
        assert "path" not in health["storage"]
    finally:
        close_store = getattr(bot.store, "close", None)
        if close_store:
            close_store()


def test_unhandled_gateway_event_is_logged_without_swallowing_context(monkeypatch, caplog):
    bot = make_bot(monkeypatch)
    try:
        with caplog.at_level(logging.ERROR, logger="pydis"):
            asyncio.run(bot.on_error("on_message"))
        assert "Unhandled Discord event" in caplog.text
        assert "on_message" in caplog.text
    finally:
        close_store = getattr(bot.store, "close", None)
        if close_store:
            close_store()


def test_log_to_reports_http_failure_and_returns_false(monkeypatch, caplog):
    bot = make_bot(monkeypatch)

    class Channel:
        async def send(self, **kwargs):
            response = SimpleNamespace(status=429, reason="Too Many Requests")
            raise discord.HTTPException(response, "rate limited")

    class Guild:
        id = 123
        def get_channel(self, channel_id):
            return Channel()

    try:
        bot.settings = lambda guild_id: {"mod_log": 456}
        with caplog.at_level(logging.WARNING, logger="pydis"):
            result = asyncio.run(bot.log_to(Guild(), "mod_log"))
        assert result is False
        assert "Discord API request failed" in caplog.text
        assert "429" in caplog.text
    finally:
        close_store = getattr(bot.store, "close", None)
        if close_store:
            close_store()
