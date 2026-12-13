import asyncio
import importlib
from types import SimpleNamespace
from pathlib import Path

import discord
from config import FILTER_DEFAULTS
from core.heat import HeatTracker
from core.utils import parse_duration
from database.db import Database
from filters.blacklist import BlacklistFilter, normalize_text
from filters.caps import CapsFilter
from filters.attachments import AttachmentFilter
from filters.characters import CharacterFilter, NewlineFilter
from filters.emoji import EmojiFilter
from filters.image_mod import ImageModerationFilter
from filters.links import InviteFilter, LinkFilter, NsfwLinkFilter
from filters.mentions import MentionFilter
from filters.spam import SimilarFilter, SpamFilter
from filters.zalgo import ZalgoFilter
from ui.help_view import HelpView
from ui.settings_view import SettingsView
from ui.setup_view import SetupView

def fake_message(content="",guild_id=10,user_id=20):
    return SimpleNamespace(content=content,guild=SimpleNamespace(id=guild_id),author=SimpleNamespace(id=user_id),attachments=[],mentions=[],role_mentions=[],mention_everyone=False)

def test_every_filter_is_disabled_by_default():
    assert FILTER_DEFAULTS and all(item["enabled"] is False for item in FILTER_DEFAULTS.values())

def test_heat_max_resets_and_decay_is_applied():
    heat=HeatTracker()
    assert heat.add(1,2,60,now=0)==(60,False)
    assert heat.get(1,2,now=30)==50
    assert heat.add(1,2,50,now=30)==(0.0,True)

def test_heat_100_is_instant_punishment():
    assert HeatTracker().add(1,2,100,now=0)==(0.0,True)

def test_duration_parser_bounds_and_format():
    assert parse_duration("10m")==600 and parse_duration("1d")==86400
    assert parse_duration("28d")==28*86400
    assert parse_duration("29d") is None and parse_duration("0m") is None
    assert parse_duration("10 minutes") is None

def test_blacklist_normalizes_spacing_symbols_leetspeak_and_repeats():
    assert normalize_text("B@D-W0RRRRD")=="badword"
    assert normalize_text("b a d w o r d")=="badword"

def test_blacklist_filter_detects_evasion_and_wildcards():
    async def run():
        detector=BlacklistFilter()
        assert await detector.detect(fake_message("b.a.d w0rd"),{"heat":100},["badword"])
        assert await detector.detect(fake_message("scam123"),{"heat":100},["scam*"])
    asyncio.run(run())

def test_caps_heat_scales_by_uppercase_characters():
    async def run():
        result=await CapsFilter().detect(fake_message("THIS IS A VERY LOUD MESSAGE"),{"min_length":8,"ratio":0.7,"heat":0.12})
        assert result is not None and result.heat>0
    asyncio.run(run())

def test_spam_and_similar_message_filters():
    async def run():
        spam=SpamFilter();message=fake_message("hi");opts={"threshold":2,"window":5,"heat":15}
        assert await spam.detect(message,opts) is None
        assert (await spam.detect(message,opts)).heat==15
        similar=SimilarFilter();opts={"threshold":2,"heat":22}
        assert await similar.detect(fake_message("same repeated sentence"),opts) is None
        assert await similar.detect(fake_message("same repeated sentence"),opts) is not None
    asyncio.run(run())

def test_link_invite_and_nsfw_filters():
    async def run():
        assert await LinkFilter().detect(fake_message("https://example.com"),{"heat":100})
        assert await InviteFilter().detect(fake_message("discord.gg/abc123"),{"heat":100})
        assert await LinkFilter().detect(fake_message("discord.gg/abc123"),{"heat":100}) is None
        assert await LinkFilter().detect(fake_message("https://trusted.example"),{"heat":100,"allowed_domains":["trusted.example"]}) is None
        assert await NsfwLinkFilter().detect(fake_message("visit pornhub.com"),{"heat":100})
        assert await LinkFilter().detect(fake_message("example.com"),{"heat":100})
    asyncio.run(run())

def test_mentions_emoji_attachments_zalgo_characters_and_newlines():
    async def run():
        mention=fake_message("@everyone");mention.mention_everyone=True;mention.mentions=[1,2]
        assert await MentionFilter().detect(mention,{"threshold":1,"heat":20})
        assert await EmojiFilter().detect(fake_message("😀"*4),{"threshold":2,"heat":12})
        attach=fake_message();attach.attachments=[object(),object(),object()]
        assert await AttachmentFilter().detect(attach,{"threshold":2,"heat":20})
        assert await ZalgoFilter().detect(fake_message("a\u0301"*5),{"threshold":2,"heat":1.5})
        assert await CharacterFilter().detect(fake_message("x"*20),{"limit":10,"heat":0.08})
        assert await NewlineFilter().detect(fake_message("a\n"*4),{"threshold":2,"heat":5})
    asyncio.run(run())

def test_image_filter_unknown_does_not_claim_detection():
    async def run():
        message=fake_message();message.attachments=[SimpleNamespace(content_type="image/png")]
        assert await ImageModerationFilter().detect(message,{"heat":100}) is None
    asyncio.run(run())

def test_database_persists_and_returns_defensive_config_copies(tmp_path:Path):
    async def run():
        path=tmp_path/"test.sqlite3";db=Database(path);await db.initialize()
        config=await db.get_config(123);config["enabled"]=True
        assert (await db.get_config(123))["enabled"] is False
        await db.save_config(123,config);assert (await db.get_config(123))["enabled"] is True
        assert await db.add_words(123,["badword","badword"])==1
        assert await db.list_words(123)==["badword"]
        assert await db.remove_word(123,"badword")
        assert await db.list_words(123)==[]
        await db.set_premium(123,True);assert await db.is_premium(123)
        await db.close()
    asyncio.run(run())

def test_database_add_words_keeps_existing_rows_after_reopen(tmp_path:Path):
    async def run():
        path=tmp_path/"words.sqlite3";first=Database(path);await first.initialize()
        await first.add_words(7,["alpha"]);await first.close()
        second=Database(path);await second.initialize()
        await second.add_words(7,["beta"])
        assert await second.list_words(7)==["alpha","beta"]
        await second.close()
    asyncio.run(run())

def test_cogs_and_views_import_and_construct():
    for name in ("cogs.automod","cogs.blword","cogs.help","ui.modals","main"):
        importlib.import_module(name)
    assert isinstance(SetupView(None),discord.ui.View)
    assert isinstance(SettingsView(None),discord.ui.View)
    assert isinstance(HelpView(),discord.ui.View)
