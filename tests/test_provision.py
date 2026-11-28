import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import discord

from bot.config import DATA_FILE
from bot.services.provision import ensure_guild, missing_permissions
from bot.store import Store


def make_guild(perms):
    g = MagicMock(spec=discord.Guild)
    g.id, g.roles, g.categories, g.default_role = 42, [], [], MagicMock()
    g.me = MagicMock(spec=discord.Member)
    g.me.guild_permissions = perms
    g.get_role, g.get_channel = MagicMock(return_value=None), MagicMock(return_value=None)
    role = MagicMock(spec=discord.Role)
    role.id, role.mention = 1, "@Staff"
    g.create_role = AsyncMock(return_value=role)

    def chan(spec):
        c = MagicMock(spec=spec)
        c.id, c.mention, c.text_channels = 2, "#x", []
        return c
    g.create_category = AsyncMock(side_effect=lambda *a, **k: chan(discord.CategoryChannel))
    g.create_text_channel = AsyncMock(side_effect=lambda *a, **k: chan(discord.TextChannel))
    return g


def test_creates_everything_when_allowed():
    bot = SimpleNamespace(store=Store(DATA_FILE), settings=lambda gid: bot.store.guild(gid))
    g = make_guild(discord.Permissions(administrator=True))
    made, problems = asyncio.run(ensure_guild(bot, g))
    s = bot.store.guild(42)
    assert not problems and s["staff_role"] and s["mod_log"] and s["msg_log"] and s["mm_log"] and s["mm_category"]
    assert g.create_role.await_count == 1 and g.create_category.await_count == 2 and g.create_text_channel.await_count == 3


def test_reports_missing_permissions_instead_of_crashing():
    bot = SimpleNamespace(store=Store(DATA_FILE), settings=lambda gid: bot.store.guild(gid))
    g = make_guild(discord.Permissions(send_messages=True))
    made, problems = asyncio.run(ensure_guild(bot, g))
    assert not made and len(problems) == 2
    assert "Manage Roles" in missing_permissions(g)
