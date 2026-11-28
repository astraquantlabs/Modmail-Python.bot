import pytest

from bot.services.starboard import make_description, should_publish


def test_starboard_publishes_at_or_above_threshold():
    assert not should_publish(2, 3)
    assert should_publish(3, 3)
    assert should_publish(5, 3)


def test_starboard_rejects_invalid_thresholds():
    with pytest.raises(ValueError, match="threshold must be at least 1"):
        should_publish(3, 0)


def test_starboard_description_handles_empty_and_long_messages():
    assert make_description("", "https://discord.com/channels/1/2/3").startswith("_No text content._")
    long_text = "x" * 5000
    result = make_description(long_text, "https://discord.com/channels/1/2/3")
    assert len(result) < 3700
    assert result.endswith("[Jump to message](https://discord.com/channels/1/2/3)")


def test_starboard_rejects_negative_reaction_counts():
    with pytest.raises(ValueError, match="reaction count cannot be negative"):
        should_publish(-1, 3)
