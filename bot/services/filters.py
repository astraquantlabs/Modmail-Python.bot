"""Pure text-analysis helpers used by automod (no Discord objects, so they are easy to unit-test)."""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional
from urllib.parse import urlparse

# ---- leaked secrets --------------------------------------------------------------------------
SECRET_PATTERNS = (
    ("Discord bot token", re.compile(r"(?<![\w-])[MNO][A-Za-z\d_-]{23,27}\.[A-Za-z\d_-]{6,7}\.[A-Za-z\d_-]{27,40}(?![\w-])")),
    ("GitHub token", re.compile(r"(?<!\w)gh[pousr]_[A-Za-z0-9]{36,255}")),
    ("API secret key", re.compile(r"(?<![\w-])sk-[A-Za-z0-9_-]{32,}")),
)


def find_secret(text: str) -> Optional[str]:
    for name, rx in SECRET_PATTERNS:
        if rx.search(text):
            return name
    return None


# ---- phishing / scams ------------------------------------------------------------------------
OFFICIAL_DOMAINS = {"discord.com", "discord.gg", "discordapp.com", "discordapp.net", "discord.media", "discord.new",
                    "discord.gift", "discord.gifts", "discordstatus.com", "steampowered.com", "steamcommunity.com",
                    "steamstatic.com"}
MIMIC = ("steamcommun", "discordapp", "discord.gg", "discord.com", "dlscord", "discorcl", "disc0rd", "discrod",
         "dicsord", "discorb")
KEYWORDS = ("gift", "nitro", "free", "claim", "airdrop", "promo", "giveaway", "drop", "verify", "security", "login", "auth")
SCAM_TEXT_RE = re.compile(
    r"(?:free|claim|get|gift(?:ed)?|redeem)\s+(?:\w+\s+){0,2}nitro|steam\s+(?:gift|giveaway)|"
    r"nitro\s+(?:gift|giveaway|for\s+free)|\bairdrop\b.{0,80}\b(?:claim|wallet)\b", re.I | re.S)


def host_of(url: str) -> str:
    try:
        return (urlparse(url if "://" in url else "http://" + url).hostname or "").lower()
    except ValueError:
        return ""


def _is(host: str, domains: Iterable[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def is_lookalike_host(host: str, trusted: Iterable[str] = ()) -> bool:
    """True for hosts that imitate Discord/Steam (e.g. discord-gift.xyz, dlscord.com)."""
    if not host or _is(host, OFFICIAL_DOMAINS) or _is(host, trusted):
        return False
    if any(m in host for m in MIMIC):
        return True
    return ("discord" in host or "steam" in host) and any(k in host for k in KEYWORDS)


# ---- message shape ---------------------------------------------------------------------------
_STRIP = re.compile(r"```.*?```|`[^`]*`|https?://\S+|<[^>\s]+>", re.S)
EMOJI_RE = re.compile(r"<a?:\w{2,32}:\d{15,25}>|[\U0001F000-\U0001FAFF\u2600-\u27BF]")
ZALGO_RE = re.compile(r"[\u0300-\u036f\u0483-\u0489\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f]{4,}")
INVISIBLE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164\ufeff]{5,}")
_INVIS_ALL = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164\ufeff]")


def caps_ratio(text: str, min_letters: int = 15) -> float:
    letters = [c for c in _STRIP.sub(" ", text) if c.isalpha()]
    if len(letters) < min_letters:
        return 0.0
    return sum(c.isupper() for c in letters) / len(letters)


def count_emoji(text: str) -> int:
    return len(EMOJI_RE.findall(text))


def formatting_abuse(text: str, newline_limit: int = 25) -> Optional[str]:
    if ZALGO_RE.search(text):
        return "zalgo text"
    if INVISIBLE_RE.search(text):
        return "invisible characters"
    if text.count("\n") >= newline_limit and "```" not in text:
        return "excessive line breaks"
    return None


# ---- custom word filter ----------------------------------------------------------------------
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})


def normalize(text: str) -> str:
    t = _INVIS_ALL.sub("", unicodedata.normalize("NFKC", text).lower()).translate(_LEET)
    return re.sub(r"(.)\1{2,}", r"\1", t)          # "fuuuck" -> "fuck"


def find_blocked(text: str, words: Iterable[str]) -> Optional[str]:
    nt = normalize(text)
    for w in words:
        nw = normalize(w).strip()
        if nw and re.search(rf"(?<![a-z]){re.escape(nw)}(?![a-z])", nt):
            return w
    return None
