import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bot.services import moderation


class FakeGuild:
    id = 10
    name = "Test server"

    def __init__(self, events):
        self.events = events
        self.kick = AsyncMock(side_effect=lambda *a, **k: self.events.append("kick"))
        self.ban = AsyncMock(side_effect=lambda *a, **k: self.events.append("ban"))


class FakeTarget:
    id = 20
    mention = "<@20>"

    def __str__(self):
        return "target"


class FakeBot:
    user = SimpleNamespace(id=1)


def test_kick_notification_is_sent_only_after_discord_kick_succeeds():
    events = []
    guild = FakeGuild(events)
    target = FakeTarget()
    mod = SimpleNamespace(id=2)
    bot = FakeBot()

    async def send_dm(*args, **kwargs):
        events.append("dm")
        return True

    with patch.object(moderation, "can_act", return_value=None), \
         patch.object(moderation, "dm", side_effect=send_dm), \
         patch.object(moderation, "add_case", return_value=1), \
         patch.object(moderation, "log_case", new=AsyncMock()):
        result = asyncio.run(moderation.perform(bot, guild, mod, target, "kick", "test", purge=False))

    assert events == ["kick", "dm"]
    assert "Kicked" in result

def test_ban_notification_is_sent_only_after_discord_ban_succeeds():
    events = []
    guild = FakeGuild(events)
    target = FakeTarget()
    mod = SimpleNamespace(id=2)
    bot = FakeBot()

    async def send_dm(*args, **kwargs):
        events.append("dm")
        return True

    with patch.object(moderation, "can_act", return_value=None), \
         patch.object(moderation, "dm", side_effect=send_dm), \
         patch.object(moderation, "add_case", return_value=1), \
         patch.object(moderation, "log_case", new=AsyncMock()):
        result = asyncio.run(moderation.perform(bot, guild, mod, target, "ban", "test"))

    assert events == ["ban", "dm"]
    assert "Banned" in result

