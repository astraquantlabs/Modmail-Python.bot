"""Validation helpers for community-facing commands."""
from __future__ import annotations

MAX_POLL_OPTIONS = 5
MAX_POLL_QUESTION = 250
MAX_POLL_OPTION = 80


def parse_poll(payload: str) -> tuple[str, list[str]]:
    """Parse ``question | option 1 | option 2`` into validated poll data."""
    parts = [part.strip() for part in (payload or "").split("|")]
    if len(parts) < 3:
        raise ValueError("Use: question | option 1 | option 2 (up to 5 options).")
    question, options = parts[0], parts[1:]
    if not question:
        raise ValueError("A poll question is required.")
    if len(question) > MAX_POLL_QUESTION:
        raise ValueError(f"The poll question must be {MAX_POLL_QUESTION} characters or fewer.")
    if not 2 <= len(options) <= MAX_POLL_OPTIONS:
        raise ValueError(f"A poll needs 2 to {MAX_POLL_OPTIONS} options.")
    if any(not option for option in options):
        raise ValueError("Poll options cannot be empty.")
    if any(len(option) > MAX_POLL_OPTION for option in options):
        raise ValueError(f"Each poll option must be {MAX_POLL_OPTION} characters or fewer.")
    if len({option.casefold() for option in options}) != len(options):
        raise ValueError("Poll options must be unique.")
    return question, options


def clean_suggestion(text: str) -> str:
    """Validate and normalize a community suggestion."""
    suggestion = " ".join((text or "").split())
    if len(suggestion) < 10:
        raise ValueError("Please provide a little more detail (at least 10 characters).")
    if len(suggestion) > 1500:
        raise ValueError("Suggestions must be 1,500 characters or fewer.")
    return suggestion
