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



class ComparableRole:
    def __init__(self, position):
        self.position = position

    def __ge__(self, other):
        return self.position >= other.position


class SecurityEventStore:
    def __init__(self):
        self.d = {"security_events": [], "cases": []}

    def save(self):
        pass


def security_test_bot(policy):
    from unittest.mock import AsyncMock

    return SimpleNamespace(
        user=SimpleNamespace(id=999),
        settings=lambda _guild_id: {"security": policy},
        store=SecurityEventStore(),
        notify_owner=AsyncMock(),
        log_to=AsyncMock(),
    )


def security_test_guild(actor_member):
    from unittest.mock import AsyncMock

    guild = SimpleNamespace(
        id=10,
        owner_id=1,
        name="test",
        me=SimpleNamespace(
            guild_permissions=SimpleNamespace(view_audit_log=True),
            top_role=ComparableRole(10),
        ),
        get_member=lambda _user_id: actor_member,
        ban=AsyncMock(),
    )
    actor_member.guild = guild
    actor_member.send = AsyncMock()
    return guild


def test_balanced_default_alerts_at_threshold_without_banning():
    async def go():
        from unittest.mock import AsyncMock

        from bot.services.security_policy import DEFAULT_SECURITY_POLICY

        actor_member = SimpleNamespace(id=123, roles=[], top_role=ComparableRole(1))
        bot = security_test_bot(DEFAULT_SECURITY_POLICY)
        guild = security_test_guild(actor_member)
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(side_effect=[
            AuditEntry(101, 501), AuditEntry(102, 502), AuditEntry(103, 503)
        ])

        for target_id in (501, 502, 503):
            await cog.guard(guild, discord.AuditLogAction.channel_delete, target_id)

        guild.ban.assert_not_awaited()
        bot.notify_owner.assert_awaited_once()
        assert bot.store.d["security_events"][-1]["outcome"] == "alert"

    asyncio.run(go())


def test_configured_trusted_user_is_exempt_from_threshold_counting():
    async def go():
        from unittest.mock import AsyncMock

        from bot.services.security_policy import DEFAULT_SECURITY_POLICY

        policy = {**DEFAULT_SECURITY_POLICY, "trusted_users": [123]}
        actor_member = SimpleNamespace(id=123, roles=[], top_role=ComparableRole(1))
        bot = security_test_bot(policy)
        guild = security_test_guild(actor_member)
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(return_value=AuditEntry(201, 501))

        await cog.guard(guild, discord.AuditLogAction.channel_delete, 501)

        assert len(cog.log[(guild.id, 123)]) == 0
        assert bot.store.d["security_events"][-1]["outcome"] == "trusted_exempt"
        guild.ban.assert_not_awaited()

    asyncio.run(go())


def test_automatic_ban_requires_explicit_policy_opt_in():
    async def go():
        from unittest.mock import AsyncMock

        from bot.services.security_policy import DEFAULT_SECURITY_POLICY

        policy = {**DEFAULT_SECURITY_POLICY, "auto_ban": True}
        actor_member = SimpleNamespace(id=123, roles=[], top_role=ComparableRole(1))
        bot = security_test_bot(policy)
        guild = security_test_guild(actor_member)
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(side_effect=[
            AuditEntry(301, 501), AuditEntry(302, 502), AuditEntry(303, 503)
        ])

        for target_id in (501, 502, 503):
            await cog.guard(guild, discord.AuditLogAction.channel_delete, target_id)

        guild.ban.assert_awaited_once()
        assert bot.store.d["security_events"][-1]["outcome"] == "ban"

    asyncio.run(go())


def test_monitor_mode_does_not_remove_an_untrusted_bot():
    async def go():
        from unittest.mock import AsyncMock

        from bot.services.security_policy import DEFAULT_SECURITY_POLICY

        policy = {**DEFAULT_SECURITY_POLICY, "mode": "monitor"}
        bot = security_test_bot(policy)
        cog = AntiNuke(bot)
        cog._matching_entry = AsyncMock(return_value=SimpleNamespace(
            id=401, user=SimpleNamespace(id=123)
        ))
        inviter = SimpleNamespace(
            roles=[],
            guild_permissions=SimpleNamespace(administrator=False, manage_guild=False),
        )
        guild = SimpleNamespace(
            id=10, owner_id=1, name="test",
            me=SimpleNamespace(guild_permissions=SimpleNamespace(view_audit_log=True)),
            get_member=lambda _uid: inviter,
            kick=AsyncMock(),
        )
        member = SimpleNamespace(id=456, bot=True)

        await cog.guard(guild, discord.AuditLogAction.bot_add, 456, bot_member=member)

        guild.kick.assert_not_awaited()
        assert bot.store.d["security_events"][-1]["outcome"] == "monitor_only"

    asyncio.run(go())
