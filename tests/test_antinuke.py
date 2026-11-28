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

def test_matching_entry_does_not_count_an_audit_entry_twice():
    cog = AntiNuke(SimpleNamespace())
    cog.seen.append(2)
    guild = AuditGuild([AuditEntry(2, 456)])

    result = asyncio.run(cog._matching_entry(
        guild, discord.AuditLogAction.channel_delete, target_id=456
    ))

    assert result is None

