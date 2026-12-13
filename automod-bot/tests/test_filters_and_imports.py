from types import SimpleNamespace
import asyncio
import importlib

import discord
from filters.attachments import AttachmentFilter
from filters.characters import CharacterFilter, NewlineFilter
from filters.emoji import EmojiFilter
from filters.links import InviteFilter, LinkFilter, NsfwLinkFilter
from filters.mentions import MentionFilter
from filters.spam import SimilarFilter
from filters.zalgo import ZalgoFilter
from filters.image_mod import ImageModerationFilter

def msg(content=""):
    return SimpleNamespace(
        content=content,
        guild=SimpleNamespace(id=1),
        author=SimpleNamespace(id=2),
        attachments=[],
        mentions=[],
        role_mentions=[],
        mention_everyone=False,
    )

def test_link_and_invite_detection():
    async def run():
        assert await LinkFilter().detect(msg("https://example.com"), {"heat":100}) is not None
        assert await InviteFilter().detect(msg("discord.gg/abc123"), {"heat":100}) is not None
        assert await NsfwLinkFilter().detect(msg("visit pornhub.com"), {"heat":100}) is not None
    asyncio.run(run())

def test_attachment_character_newline_and_zalgo_detection():
    async def run():
        attachment_message=msg()
        attachment_message.attachments=[object() for _ in range(3)]
        assert await AttachmentFilter().detect(attachment_message,{"threshold":2,"heat":20}) is not None
        assert await CharacterFilter().detect(msg("x"*20),{"limit":10,"heat":0.08}) is not None
        assert await NewlineFilter().detect(msg("a\n"*4),{"threshold":2,"heat":5}) is not None
        assert await ZalgoFilter().detect(msg("a\u0301"*5),{"threshold":2,"heat":1.5}) is not None
    asyncio.run(run())

def test_mention_and_emoji_detection():
    async def run():
        mention_message=msg("@everyone")
        mention_message.mention_everyone=True
        mention_message.mentions=[1,2]
        assert await MentionFilter().detect(mention_message,{"threshold":1,"heat":20}) is not None
        assert await EmojiFilter().detect(msg("😀"*4),{"threshold":2,"heat":12}) is not None
    asyncio.run(run())

def test_similar_message_detection():
    async def run():
        detector=SimilarFilter()
        settings={"threshold":2,"heat":22}
        assert await detector.detect(msg("same repeated sentence"),settings) is None
        assert await detector.detect(msg("same repeated sentence"),settings) is not None
    asyncio.run(run())

def test_image_filter_unknown_does_not_claim_detection():
    async def run():
        attachment=SimpleNamespace(content_type="image/png")
        message=msg()
        message.attachments=[attachment]
        assert await ImageModerationFilter().detect(message,{"heat":100}) is None
    asyncio.run(run())

def test_all_runtime_extensions_and_views_import():
    for name in ("cogs.automod","cogs.blword","cogs.help","ui.setup_view","ui.settings_view","ui.modals","ui.help_view","main"):
        importlib.import_module(name)
    assert discord.__version__
