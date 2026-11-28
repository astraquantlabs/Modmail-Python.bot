from bot.services.filters import (caps_ratio, count_emoji, find_blocked, find_secret, formatting_abuse,
                                  is_lookalike_host, SCAM_TEXT_RE)

FAKE_TOKEN = "MTIzNDU2Nzg5MDEyMzQ1Njc4.GabcDE." + "x" * 27


def test_secrets():
    assert find_secret(f"my token is {FAKE_TOKEN}") == "Discord bot token"
    assert find_secret("ghp_" + "a" * 36) == "GitHub token"
    assert find_secret("how do I load a token from .env in discord.py?") is None


def test_lookalike_hosts():
    assert is_lookalike_host("discord-gift.xyz")
    assert is_lookalike_host("dlscord.com")
    assert is_lookalike_host("steamcommunnity.com")
    assert not is_lookalike_host("discord.com") and not is_lookalike_host("cdn.discordapp.com")
    assert not is_lookalike_host("discordpy.readthedocs.io", {"discordpy.readthedocs.io"})
    assert not is_lookalike_host("discord.js.org")        # not phishing (the link rule handles it)
    assert not is_lookalike_host("github.com")


def test_scam_text():
    assert SCAM_TEXT_RE.search("claim your free nitro here")
    assert not SCAM_TEXT_RE.search("how do I use asyncio.gather?")


def test_shape():
    assert caps_ratio("THIS IS A VERY LOUD MESSAGE") > 0.9
    assert caps_ratio("Hello there, how are you today?") < 0.2
    assert caps_ratio("MAX_SIZE = 5") == 0.0                     # too short
    assert caps_ratio("```\nTHIS IS A VERY LOUD CONSTANT BLOCK\n```") == 0.0
    assert count_emoji("😀" * 15) == 15 and count_emoji("hello") == 0
    assert formatting_abuse("h\u0335\u0300\u0301\u0302\u0303ello") == "zalgo text"
    assert formatting_abuse("a\u200b\u200b\u200b\u200b\u200bb") == "invisible characters"
    assert formatting_abuse("\n" * 30) == "excessive line breaks"
    assert formatting_abuse("```\n" + "x\n" * 40 + "```") is None
    assert formatting_abuse("normal text") is None


def test_words():
    assert find_blocked("you are a b4dword", ["badword"]) == "badword"
    assert find_blocked("baaaadword!!", ["badword"]) == "badword"
    assert find_blocked("a badwordish thing", ["badword"]) is None      # whole words only
    assert find_blocked("hello", []) is None
