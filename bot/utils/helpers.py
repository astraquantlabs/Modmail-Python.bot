from __future__ import annotations

import contextlib
import re
from typing import Optional

import discord

from bot.config import COLOR

UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


def E(title=None, desc=None, color=COLOR, **kw) -> discord.Embed:
    """Short embed factory."""
    return discord.Embed(title=title, description=desc, color=color, **kw)


def parse_duration(s: str) -> Optional[int]:
    """'1h30m' -> 5400. Returns None when the text is not a valid duration."""
    s = s.strip().lower().replace(" ", "")
    parts = re.findall(r"(\d+)([smhdw])", s)
    if not parts or "".join(f"{n}{u}" for n, u in parts) != s:
        return None
    return sum(int(n) * UNITS[u] for n, u in parts)


def human(secs: int) -> str:
    out = []
    for name, n in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        if secs >= n:
            out.append(f"{secs // n}{name}")
            secs %= n
    return " ".join(out) or "0s"


async def dm(user, text=None, **kw) -> bool:
    """Send a DM, silently ignoring closed DMs."""
    try:
        await user.send(text, **kw)
        return True
    except (discord.HTTPException, AttributeError):
        return False


async def safe_delete(message: discord.Message) -> None:
    with contextlib.suppress(discord.HTTPException):
        await message.delete()
