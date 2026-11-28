import asyncio
from datetime import timedelta
from types import SimpleNamespace

import discord

from bot.cogs.antinuke import AntiNuke


class AuditEntry:
    def __init__(self, entry_id, target_id, *, age_seconds=1):
        self.id = entry_id
        self.target = SimpleNamespace(id=target_id)
        self.created_at = discord.utils.utcnow() - timedelta(seconds=age_seconds)
        self.user = SimpleNamespace(id=123)


class AuditGuild:
    def __init__(self, entries):
        self.entries = entries
        self.calls = []

    async def audit_logs(self, *, limit, action):
        self.calls.append((limit, action))
        for entry in self.entries:
            yield entry


def test_matching_entry_correlates_exact_target_not_latest_event():
    cog = AntiNuke(SimpleNamespace())
    guild = AuditGuild([
        AuditEntry(1, 999),
        AuditEntry(2, 456),
    ])

    result = asyncio.run(cog._matching_entry(
        guild, discord.AuditLogAction.channel_delete, target_id=456
    ))

    assert result.id == 2
    assert guild.calls[0][0] == 10


def test_matching_entry_ignores_stale_audit_entries():
    cog = AntiNuke(SimpleNamespace())
    guild = AuditGuild([AuditEntry(1, 456, age_seconds=60)])

    result = asyncio.run(cog._matching_entry(
        guild, discord.AuditLogAction.channel_delete, target_id=456
    ))

    assert result is None

def test_guard_does_not_count_a_seen_audit_entry_twice():
    async def go():
        from unittest.mock import AsyncMock

        bot = SimpleNamespace(user=SimpleNamespace(id=999), notify_owner=AsyncMock())
        cog = AntiNuke(bot)
        cog.seen.append(2)
        guild = AuditGuild([AuditEntry(2, 456)])
        guild.id = 10
        guild.owner_id = 1
        guild.name = "test"
        guild.me = SimpleNamespace(
            guild_permissions=SimpleNamespace(view_audit_log=True)
        )
        guild.get_member = lambda _user_id: None

        await cog.guard(guild, discord.AuditLogAction.channel_delete, target_id=456)

        assert len(cog.log[(guild.id, 123)]) == 0

    asyncio.run(go())



def test_audit_log_retries_do_not_hold_the_shared_bookkeeping_lock():
    async def go():
        from unittest.mock import AsyncMock

        first_started = asyncio.Event()
        second_started = asyncio.Event()
        release_first = asyncio.Event()

        class ConcurrentAuditGuild(AuditGuild):
            async def audit_logs(self, *, limit, action):
                self.calls.append((limit, action))
                if len(self.calls) == 1:
                    first_started.set()
                    await release_first.wait()
                else:
                    second_started.set()
                yield AuditEntry(77, 456)

        guild = ConcurrentAuditGuild([])
        guild.id = 10
        guild.owner_id = 1
        guild.name = "test"
        guild.me = SimpleNamespace(
            guild_permissions=SimpleNamespace(view_audit_log=True),
            top_role=SimpleNamespace(),
        )
        guild.get_member = lambda _user_id: None
        bot = SimpleNamespace(user=SimpleNamespace(id=999), notify_owner=AsyncMock())
        cog = AntiNuke(bot)

        first = asyncio.create_task(cog.guard(guild, discord.AuditLogAction.channel_delete, 456))
        await asyncio.wait_for(first_started.wait(), timeout=1)
        second = asyncio.create_task(cog.guard(guild, discord.AuditLogAction.channel_delete, 456))
        try:
            await asyncio.wait_for(second_started.wait(), timeout=0.2)
        finally:
            release_first.set()
        await asyncio.gather(first, second)

        assert len(cog.seen) == 1
        assert len(cog.log[(guild.id, 123)]) == 1

    asyncio.run(go())


def test_bot_add_by_authorised_server_manager_is_not_kicked():
    async def go():
        from unittest.mock import AsyncMock

        actor = SimpleNamespace(id=123)
        entry = SimpleNamespace(id=77, user=actor)
        bot = SimpleNamespace(user=SimpleNamespace(id=999), notify_owner=AsyncMock())
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(return_value=entry)

        authorised = SimpleNamespace(
            guild_permissions=SimpleNamespace(administrator=False, manage_guild=True)
        )
        guild = SimpleNamespace(
            id=10, owner_id=1, name="test",
            me=SimpleNamespace(guild_permissions=SimpleNamespace(view_audit_log=True)),
            get_member=lambda _uid: authorised,
            kick=AsyncMock(),
        )
        member = SimpleNamespace(id=456, bot=True)

        await cog.guard(guild, discord.AuditLogAction.bot_add, 456, bot_member=member)

        guild.kick.assert_not_awaited()
        bot.notify_owner.assert_awaited_once()

    asyncio.run(go())


def test_bot_add_is_not_automatically_removed_when_inviter_cannot_be_verified():
    async def go():
        from unittest.mock import AsyncMock

        actor = SimpleNamespace(id=123)
        entry = SimpleNamespace(id=78, user=actor)
        bot = SimpleNamespace(user=SimpleNamespace(id=999), notify_owner=AsyncMock())
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(return_value=entry)

        async def fail_fetch(_uid):
            response = SimpleNamespace(status=404, reason="Not Found")
            raise discord.NotFound(response=response, message="member not found")

        guild = SimpleNamespace(
            id=10, owner_id=1, name="test",
            me=SimpleNamespace(guild_permissions=SimpleNamespace(view_audit_log=True)),
            get_member=lambda _uid: None,
            fetch_member=fail_fetch,
            kick=AsyncMock(),
        )
        member = SimpleNamespace(id=456, bot=True)

        await cog.guard(guild, discord.AuditLogAction.bot_add, 456, bot_member=member)

        guild.kick.assert_not_awaited()
        bot.notify_owner.assert_awaited_once()

    asyncio.run(go())


def test_bot_add_by_non_manager_is_removed():
    async def go():
        from unittest.mock import AsyncMock

        actor = SimpleNamespace(id=123)
        entry = SimpleNamespace(id=79, user=actor)
        bot = SimpleNamespace(user=SimpleNamespace(id=999), notify_owner=AsyncMock())
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(return_value=entry)

        inviter = SimpleNamespace(
            guild_permissions=SimpleNamespace(administrator=False, manage_guild=False)
        )
        guild = SimpleNamespace(
            id=10, owner_id=1, name="test",
            me=SimpleNamespace(guild_permissions=SimpleNamespace(view_audit_log=True)),
            get_member=lambda _uid: inviter,
            kick=AsyncMock(),
        )
        member = SimpleNamespace(id=456, bot=True)

        await cog.guard(guild, discord.AuditLogAction.bot_add, 456, bot_member=member)

        guild.kick.assert_awaited_once_with(
            member, reason="Anti-nuke: bot added by a non-manager"
        )

    asyncio.run(go())
