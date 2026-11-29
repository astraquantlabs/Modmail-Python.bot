from bot.services.moderation_analytics import summarize_cases


def test_summary_only_counts_selected_guild_and_time_window():
    cases = [
        {"id": 1, "guild": 10, "user": 20, "mod": 30, "action": "warn", "at": 900, "reason": "spam"},
        {"id": 2, "guild": 10, "user": 20, "mod": 31, "action": "timeout 10m", "at": 950, "reason": "flood"},
        {"id": 3, "guild": 11, "user": 20, "mod": 30, "action": "ban", "at": 990, "reason": "other guild"},
        {"id": 4, "guild": 10, "user": 22, "mod": 30, "action": "ban", "at": 800, "reason": "old"},
    ]

    result = summarize_cases(cases, guild_id=10, since=850)

    assert result["total"] == 2
    assert result["actions"] == {"warn": 1, "timeout": 1}
    assert result["top_moderators"] == [(30, 1), (31, 1)]
    assert result["unique_targets"] == 1
    assert result["automated"] == 0


def test_summary_identifies_automod_cases_and_handles_empty_data():
    cases = [
        {"id": 1, "guild": 10, "user": 20, "mod": 99, "action": "automod: link", "at": 100, "reason": "link"},
        {"id": 2, "guild": 10, "user": 21, "mod": 99, "action": "timeout 10m", "at": 101, "reason": "Automod: spam"},
    ]

    result = summarize_cases(cases, guild_id=10, since=0)

    assert result["automated"] == 2
    assert result["unique_targets"] == 2
    assert summarize_cases([], guild_id=10, since=0)["total"] == 0


def test_summary_ignores_malformed_or_unrelated_case_records():
    cases = [
        {"guild": 10, "at": 100, "action": "warn", "mod": 2, "user": 3},
        {"guild": 10, "at": "bad", "action": "ban", "mod": 2, "user": 4},
        {"guild": 10, "at": 100, "action": "kick", "mod": 2, "user": 5},
    ]

    result = summarize_cases(cases, guild_id=10, since=50)

    assert result["total"] == 2
