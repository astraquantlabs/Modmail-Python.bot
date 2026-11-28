"""Pure helpers for the optional starboard feature."""
from __future__ import annotations

MAX_DESCRIPTION_LENGTH = 3500


def should_publish(count: int, threshold: int) -> bool:
    """Return whether a reaction count meets a configured starboard threshold."""
    if threshold < 1:
        raise ValueError("threshold must be at least 1")
    if count < 0:
        raise ValueError("reaction count cannot be negative")
    return count >= threshold


def make_description(content: str, jump_url: str) -> str:
    """Build a Discord-embed-safe description with a source link."""
    body = (content or "").strip() or "_No text content._"
    if len(body) > MAX_DESCRIPTION_LENGTH:
        body = body[: MAX_DESCRIPTION_LENGTH - 3].rstrip() + "..."
    return f"{body}\n\n[Jump to message]({jump_url})"
