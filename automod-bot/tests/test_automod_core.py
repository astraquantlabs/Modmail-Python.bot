import asyncio
from pathlib import Path
from types import SimpleNamespace
from config import FILTER_DEFAULTS
from core.heat import HeatTracker
from core.utils import parse_duration
from database.db import Database
from filters.blacklist import BlacklistFilter, normalize_text
from filters.caps import CapsFilter
from filters.spam import SpamFilter

def fake_message(content="",guild_id=10,user_id=20):
    return SimpleNamespace(content=content,guild=SimpleNamespace(id=guild_id),author=SimpleNamespace(id=user_id))

def test_every_filter_is_disabled_by_default():
    assert FILTER_DEFAULTS
    assert all(item["enabled"] is False for item in FILTER_DEFAULTS.values())

def test_heat_max_resets_and_decay_is_applied():
    heat=HeatTracker()
    value,reached=heat.add(1,2,60,now=0)
    assert value==60 and not reached
    assert heat.get(1,2,now=30)==50
    assert heat.add(1,2,50,now=30)==(0.0,True)

def test_heat_100_is_instant_punishment():
    assert HeatTracker().add(1,2,100,now=0)==(0.0,True)

def test_duration_parser_bounds_and_format():
    assert parse_duration("10m")==600
    assert parse_duration("1d")==86400
    assert parse_duration("28d")==28*86400
    assert parse_duration("29d") is None
    assert parse_duration("0m") is None
    assert parse_duration("10 minutes") is None

def test_blacklist_normalizes_spacing_symbols_and_leetspeak():
    assert normalize_text("B@D-W0RD")=="badword"
    assert normalize_text("b a d w o r d")=="badword"

def test_blacklist_filter_detects_common_evasion():
    async def run():
        result=await BlacklistFilter().detect(fake_message("b.a.d w0rd"),{"heat":100},["badword"])
        assert result is not None and result.heat==100
    asyncio.run(run())

def test_blacklist_filter_supports_wildcards():
    async def run():
        result=await BlacklistFilter().detect(fake_message("scam123"),{"heat":100},["scam*"])
        assert result is not None
    asyncio.run(run())

def test_caps_heat_scales_by_uppercase_characters():
    async def run():
        result=await CapsFilter().detect(fake_message("THIS IS A VERY LOUD MESSAGE"),{"min_length":8,"ratio":0.7,"heat":0.12})
        assert result is not None and result.heat>0
    asyncio.run(run())

def test_spam_filter_triggers_at_configured_count():
    async def run():
        detector=SpamFilter();message=fake_message("hi");settings={"threshold":2,"window":5,"heat":15}
        assert await detector.detect(message,settings) is None
        assert (await detector.detect(message,settings)).heat==15
    asyncio.run(run())

def test_database_persists_config_and_caches_blacklist(tmp_path:Path):
    async def run():
        db=Database(tmp_path/"test.sqlite3")
        await db.initialize()
        config=await db.get_config(123);config["enabled"]=True;await db.save_config(123,config)
        assert (await db.get_config(123))["enabled"] is True
        assert await db.add_words(123,["badword","badword"])==1
        assert await db.list_words(123)==["badword"]
        assert await db.remove_word(123,"badword") is True
        assert await db.list_words(123)==[]
        await db.set_premium(123,True)
        assert await db.is_premium(123) is True
        await db.close()
    asyncio.run(run())
