import asyncio
import datetime as dt
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from bot.cogs.automod import AutoMod
from bot.config import DATA_FILE
from bot.store import Store


def make_bot():
    store = Store(DATA_FILE)
    bot = SimpleNamespace(store=store, user=SimpleNamespace(id=1), suppressed_deletes=set(),
                          settings=lambda gid: store.guild(gid), log_to=AsyncMock(), is_exempt=lambda m: False)
    return bot


def make_msg(text, *, member_age_days=365, attachments=()):
    guild = MagicMock(spec=discord.Guild)
    guild.id, guild.name = 10, "Test"
    author = MagicMock(spec=discord.Member)
    author.id = 99
    author.guild_permissions = discord.Permissions.none()
    author.joined_at = discord.utils.utcnow() - dt.timedelta(days=member_age_days)
    msg = MagicMock(spec=discord.Message)
    msg.id, msg.guild, msg.author, msg.content = 5, guild, author, text
    msg.attachments, msg.mentions, msg.role_mentions = list(attachments), [], []
    msg.channel = MagicMock()
    msg.channel.id = 7
    msg.channel.send, msg.channel.purge, msg.delete = AsyncMock(), AsyncMock(), AsyncMock()
    return msg


def run(coro):
    return asyncio.run(coro)


def setup_cog():
    async def go():
        return AutoMod(make_bot())
    cog = asyncio.run(go())
    cog.cleanup.cancel()
    return cog


def test_clean_messages_pass():
    for text in ["Hello, how do I use asyncio.gather?", "See https://docs.python.org/3/library/asyncio.html",
                 "https://discordpy.readthedocs.io/en/stable/", "MAX_SIZE = 5", "lol", ""]:
        cog = setup_cog()                      # fresh state per message (6 quick messages would rightly trip the flood rule)
        with patch("bot.cogs.automod.perform", new=AsyncMock(return_value="ok")):
            assert run(cog.check(make_msg(text))) is False, repr(text)


def test_secret_removed_without_punishment():
    cog = setup_cog()
    msg = make_msg("token: MTIzNDU2Nzg5MDEyMzQ1Njc4.GabcDE." + "x" * 27)
    with patch("bot.cogs.automod.perform", new=AsyncMock()) as perform, patch("bot.cogs.automod.dm", new=AsyncMock()):
        assert run(cog.check(msg)) is True
    msg.delete.assert_awaited()
    perform.assert_not_awaited()
    logged = cog.bot.log_to.await_args.args[2].description
    assert "xxxxxxxx" not in logged                         # the secret is never copied into the log


def test_phishing_times_out_old_accounts_and_bans_new_ones():
    cog = setup_cog()
    with patch("bot.cogs.automod.perform", new=AsyncMock(return_value="ok")) as perform:
        assert run(cog.check(make_msg("free gift https://discord-gift.xyz/abc"))) is True
        assert perform.await_args.args[4] == "timeout"
        assert run(cog.check(make_msg("free gift https://discord-gift.xyz/abc", member_age_days=0))) is True
        assert perform.await_args.args[4] == "ban"


def test_content_rules():
    cog = setup_cog()
    for text in ["THIS IS A VERY LOUD MESSAGE HERE", "😀" * 16, "z\u0335\u0300\u0301\u0302\u0303z", "check http://evil.example.com"]:
        msg = make_msg(text)
        with patch("bot.cogs.automod.perform", new=AsyncMock(return_value="ok")):
            assert run(cog.check(msg)) is True, text
        msg.delete.assert_awaited()


def test_strikes_escalate_to_timeout():
    cog = setup_cog()
    with patch("bot.cogs.automod.perform", new=AsyncMock(return_value="ok")) as perform:
        for _ in range(2):
            run(cog.check(make_msg("see http://evil.example.com")))
        perform.assert_not_awaited()
        run(cog.check(make_msg("see http://evil.example.com")))      # 3rd strike -> 10 minute timeout
        assert perform.await_args.args[4] == "timeout" and perform.await_args.args[6] == 600


def test_duplicates_and_edits():
    cog = setup_cog()
    with patch("bot.cogs.automod.perform", new=AsyncMock(return_value="ok")):
        results = [run(cog.check(make_msg("buy my thing now"))) for _ in range(4)]
        assert results == [False, False, False, True]
        cog2 = setup_cog()
        assert not any(run(cog2.check(make_msg("buy my thing now"), edited=True)) for _ in range(10))   # edits don't count



def test_strike_escalation_uses_per_guild_security_policy():
    cog = setup_cog()
    cog.bot.settings(10)["security"].update({
        "strike_window": 120,
        "strike_steps": [[2, 90], [4, 300]],
    })

    first = cog.add_strike((10, 99))
    second = cog.add_strike((10, 99))
    third = cog.add_strike((10, 99))

    assert first == (1, 0)
    assert second == (2, 90)
    assert third == (3, 0)
