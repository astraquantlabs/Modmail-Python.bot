import pytest

from bot.services.community import clean_suggestion, parse_poll


def test_parse_poll_accepts_two_to_five_options():
    assert parse_poll("Best language? | Python | Rust") == (
        "Best language?", ["Python", "Rust"]
    )


def test_parse_poll_rejects_missing_or_too_many_options():
    with pytest.raises(ValueError):
        parse_poll("Choose one | Python")
    with pytest.raises(ValueError):
        parse_poll("Choose one | A | B | C | D | E | F")


def test_parse_poll_rejects_empty_duplicate_and_overlong_options():
    for payload in ("Question | A | ", "Question | A | a", "Question | " + "x" * 81 + " | B"):
        with pytest.raises(ValueError):
            parse_poll(payload)


def test_clean_suggestion_normalizes_whitespace_and_enforces_limits():
    assert clean_suggestion("  Add   Python   help  ") == "Add Python help"
    with pytest.raises(ValueError):
        clean_suggestion("short")
    with pytest.raises(ValueError):
        clean_suggestion("x" * 1501)
