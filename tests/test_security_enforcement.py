import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.services import security_enforcement


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        ("warn", "warn"),
        ("timeout", "timeout"),
        ("kick", "kick"),
        ("ban", "ban"),
        ("quarantine", "jail"),
    ],
)
def test_security_action_uses_shared_moderation_path(monkeypatch, requested, expected):
    async def go():
        fake_perform = AsyncMock(return_value="action completed")
        monkeypatch.setattr(security_enforcement, "perform", fake_perform)
        bot = SimpleNamespace(user=SimpleNamespace(id=999))
        guild = SimpleNamespace(id=42)
        target = SimpleNamespace(id=123)

        result = await security_enforcement.apply_security_action(
            bot, guild, target, requested, "security test", duration=300
        )

        assert result == "action completed"
        fake_perform.assert_awaited_once_with(
            bot, guild, bot.user, target, expected, "security test", 300,
            auto=True, purge=False,
        )

    asyncio.run(go())


def test_security_action_rejects_unsupported_actions_without_side_effects(monkeypatch):
    async def go():
        fake_perform = AsyncMock()
        monkeypatch.setattr(security_enforcement, "perform", fake_perform)
        bot = SimpleNamespace(user=SimpleNamespace(id=999))

        result = await security_enforcement.apply_security_action(
            bot, SimpleNamespace(id=42), SimpleNamespace(id=123),
            "delete_everything", "not supported",
        )

        assert result.startswith("❌ Unsupported security action")
        fake_perform.assert_not_awaited()

    asyncio.run(go())
