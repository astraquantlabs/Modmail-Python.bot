import asyncio
import time
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.cogs.raidguard import RaidGuard
from bot.services.security_policy import DEFAULT_SECURITY_POLICY


def make_member(guild, member_id, age_days):
    member = SimpleNamespace(
        id=member_id,
        bot=False,
        created_at=__import__("discord").utils.utcnow() - timedelta(days=age_days),
        guild=guild,
    )
    return member


def make_bot(policy):
    return SimpleNamespace(
        user=SimpleNamespace(id=999),
        settings=lambda _guild_id: {
            "security": policy,
            "automod": {"joinraid": True},
        },
        log_to=AsyncMock(),
    )


def test_join_burst_activates_raid_mode_and_screens_young_accounts(monkeypatch):
    async def go():
        from bot.cogs import raidguard

        action = AsyncMock(return_value="kicked")
        monkeypatch.setattr(raidguard, "apply_security_action", action)
        policy = {
            **DEFAULT_SECURITY_POLICY,
            "join_threshold": 2,
            "join_window": 15,
            "raid_duration": 120,
            "min_account_age_days": 7,
        }
        bot = make_bot(policy)
        guild = SimpleNamespace(id=42, owner_id=500)
        members = {}
        guild.get_member = lambda member_id: members.get(member_id)
        old_member = make_member(guild, 1, 60)
        young_member = make_member(guild, 2, 1)
        members.update({1: old_member, 2: young_member})
        cog = RaidGuard(bot)

        await cog.on_member_join(old_member)
        await cog.on_member_join(young_member)

        assert cog.active(guild.id)
        assert action.await_count == 1
        action.assert_awaited_once_with(
            bot, guild, young_member, "kick",
            "Raid protection: young account joined during a verified join burst.",
        )

    asyncio.run(go())


def test_account_age_alone_does_not_trigger_a_punishment(monkeypatch):
    async def go():
        from bot.cogs import raidguard

        action = AsyncMock()
        monkeypatch.setattr(raidguard, "apply_security_action", action)
        bot = make_bot(DEFAULT_SECURITY_POLICY)
        guild = SimpleNamespace(id=42)
        member = make_member(guild, 1, 1)
        guild.get_member = lambda _member_id: member
        cog = RaidGuard(bot)

        await cog.screen(member)

        action.assert_not_awaited()

    asyncio.run(go())


def test_expired_raid_mode_does_not_screen_new_members(monkeypatch):
    async def go():
        from bot.cogs import raidguard

        action = AsyncMock()
        monkeypatch.setattr(raidguard, "apply_security_action", action)
        bot = make_bot(DEFAULT_SECURITY_POLICY)
        guild = SimpleNamespace(id=42)
        member = make_member(guild, 1, 1)
        guild.get_member = lambda _member_id: member
        cog = RaidGuard(bot)
        cog.until[guild.id] = time.time() - 1

        await cog.screen(member)

        assert not cog.active(guild.id)
        action.assert_not_awaited()

    asyncio.run(go())


def test_join_raid_can_be_disabled_per_guild():
    async def go():
        policy = DEFAULT_SECURITY_POLICY
        bot = SimpleNamespace(
            settings=lambda _guild_id: {
                "security": policy,
                "automod": {"joinraid": False},
            },
            log_to=AsyncMock(),
        )
        guild = SimpleNamespace(id=42)
        member = make_member(guild, 1, 1)
        guild.get_member = lambda _member_id: member
        cog = RaidGuard(bot)

        await cog.on_member_join(member)

        assert len(cog.joins[guild.id]) == 0
        assert not cog.active(guild.id)

    asyncio.run(go())



def test_trusted_user_is_exempt_from_raid_screening(monkeypatch):
    async def go():
        from bot.cogs import raidguard

        action = AsyncMock()
        monkeypatch.setattr(raidguard, "apply_security_action", action)
        policy = {**DEFAULT_SECURITY_POLICY, "trusted_users": [1]}
        bot = make_bot(policy)
        guild = SimpleNamespace(id=42, owner_id=500)
        member = make_member(guild, 1, 1)
        member.roles = []
        guild.get_member = lambda _member_id: member
        cog = RaidGuard(bot)
        cog.until[guild.id] = time.time() + 120

        await cog.screen(member)

        action.assert_not_awaited()

    asyncio.run(go())


def test_trusted_role_is_exempt_from_raid_screening(monkeypatch):
    async def go():
        from bot.cogs import raidguard

        action = AsyncMock()
        monkeypatch.setattr(raidguard, "apply_security_action", action)
        policy = {**DEFAULT_SECURITY_POLICY, "trusted_roles": [88]}
        bot = make_bot(policy)
        guild = SimpleNamespace(id=42, owner_id=500)
        member = make_member(guild, 2, 1)
        member.roles = [SimpleNamespace(id=88)]
        guild.get_member = lambda _member_id: member
        cog = RaidGuard(bot)
        cog.until[guild.id] = time.time() + 120

        await cog.screen(member)

        action.assert_not_awaited()

    asyncio.run(go())
