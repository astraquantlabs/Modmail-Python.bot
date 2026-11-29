"""Tests for code-runner guild policy, hard limits and storage compatibility."""
import json

import pytest

from bot.services.programming.limits import (
    DEFAULT_PROGRAMMING_SETTINGS,
    ExecutionLimiter,
    effective_limits,
    has_execution_access,
)


def test_programming_defaults_are_staff_only_and_code_blocks_are_opt_in():
    assert DEFAULT_PROGRAMMING_SETTINGS["access_mode"] == "staff"
    assert DEFAULT_PROGRAMMING_SETTINGS["runner_enabled"] is False
    assert DEFAULT_PROGRAMMING_SETTINGS["code_blocks_enabled"] is False


def test_access_modes_allow_expected_members_and_elevated_users():
    assert has_execution_access("everyone", user_id=10)
    assert has_execution_access("staff", user_id=10, is_staff=True)
    assert not has_execution_access("staff", user_id=10, is_staff=False)
    assert has_execution_access("roles", user_id=10, member_role_ids=[4, 8], allowed_role_ids=[8])
    assert not has_execution_access("roles", user_id=10, member_role_ids=[4], allowed_role_ids=[8])
    assert not has_execution_access("roles", user_id=10, member_role_ids=[4], allowed_role_ids=[])
    assert has_execution_access("roles", user_id=10, is_admin=True, allowed_role_ids=[])


def test_access_mode_rejects_unknown_mode():
    assert not has_execution_access("unknown", user_id=10, is_staff=True)


def test_effective_limits_never_allow_server_settings_to_raise_hard_ceilings():
    cooldown, quota, window = effective_limits({
        "cooldown_seconds": 1,
        "guild_quota": 999,
        "quota_window_seconds": 1,
    })
    assert cooldown >= 5
    assert quota <= 100
    assert window == 3600


def test_limiter_enforces_user_cooldown_and_guild_rolling_quota():
    limiter = ExecutionLimiter()
    first = limiter.consume(1, 10, now=100)
    second = limiter.consume(1, 10, now=105)
    third = limiter.consume(1, 11, now=106, settings={"guild_quota": 2})
    fourth = limiter.consume(1, 12, now=107, settings={"guild_quota": 2})

    assert first.allowed
    assert not second.allowed and second.reason == "cooldown"
    assert third.allowed
    assert not fourth.allowed and fourth.reason == "guild_quota"


def test_limiter_keeps_guild_quotas_separate_and_expires_old_events():
    limiter = ExecutionLimiter()
    assert limiter.consume(1, 10, now=0, settings={"guild_quota": 1}).allowed
    assert limiter.consume(2, 10, now=1, settings={"guild_quota": 1}).allowed
    assert limiter.consume(1, 11, now=3601, settings={"guild_quota": 1}).allowed


def test_limiter_counters_are_in_memory_and_reset_with_a_new_instance():
    first = ExecutionLimiter()
    assert first.consume(1, 10, now=100).allowed
    assert not first.consume(1, 10, now=101).allowed
    second = ExecutionLimiter()
    assert second.consume(1, 10, now=101).allowed


def test_json_store_adds_programming_defaults_to_existing_guild_settings(tmp_path):
    from bot.store import Store

    path = tmp_path / "state.json"
    path.write_text(json.dumps({"settings": {"123": {"staff_role": 55}}}), encoding="utf-8")
    store = Store(path)
    settings = store.guild(123)

    assert settings["staff_role"] == 55
    assert settings["programming"]["access_mode"] == "staff"
    assert settings["programming"]["runner_enabled"] is False


def test_sqlite_store_adds_programming_defaults_to_existing_guild_settings(tmp_path):
    from bot.sqlite_store import SQLiteStore

    store = SQLiteStore(tmp_path / "state.sqlite3")
    settings = store.guild(123)
    assert settings["programming"]["access_mode"] == "staff"
    assert settings["programming"]["runner_enabled"] is False
    store.close()


@pytest.mark.parametrize("programming", [
    "not-an-object",
    {"runner_enabled": "yes"},
    {"access_mode": "admins"},
    {"allowed_role_ids": [1, 1]},
    {"allowed_role_ids": [0]},
    {"enabled_languages": ["bash"]},
    {"cooldown_seconds": 1},
    {"guild_quota": 1000},
])
def test_store_rejects_malformed_programming_settings(programming):
    from bot.store import Store

    with pytest.raises(ValueError):
        Store._validate_loaded_data({"settings": {"1": {"programming": programming}}})


def test_code_block_parser_accepts_one_complete_allowlisted_fence():
    from bot.services.programming.submissions import parse_code_block

    request = parse_code_block("```python\nprint('hello')\n```")

    assert request == ("python", "print('hello')")


@pytest.mark.parametrize("content", [
    "plain text",
    "```bash\necho no\n```",
    "```python\nprint(1)\n```\nextra text",
    "```python\nprint(1)\n```\n```python\nprint(2)\n```",
    "```python print(1) ```",
])
def test_code_block_parser_rejects_non_single_or_unknown_fences(content):
    from bot.services.programming.submissions import parse_code_block

    assert parse_code_block(content) is None


def test_submission_validation_preserves_source_and_stdin():
    from bot.services.programming.submissions import validate_submission

    source, stdin = validate_submission("python", "print(input())", "hello\n")

    assert source == "print(input())"
    assert stdin == "hello\n"


@pytest.mark.parametrize("language", ["bash", "rust", "", None])
def test_submission_validation_rejects_unsupported_languages(language):
    from bot.services.programming.submissions import validate_submission

    with pytest.raises(ValueError):
        validate_submission(language, "pass", "")


def test_submission_validation_enforces_utf8_byte_limits():
    from bot.services.programming.submissions import validate_submission
    from bot.services.programming.submissions import MAX_SOURCE_BYTES, MAX_STDIN_BYTES

    with pytest.raises(ValueError, match="source"):
        validate_submission("python", "é" * (MAX_SOURCE_BYTES // 2 + 1), "")
    with pytest.raises(ValueError, match="standard input"):
        validate_submission("python", "pass", "x" * (MAX_STDIN_BYTES + 1))


@pytest.mark.parametrize(("filename", "expected"), [
    ("main.py", "python"),
    ("main.js", "javascript"),
    ("main.c", "c"),
    ("main.cpp", "cpp"),
    ("Main.java", "java"),
    ("notes.txt", None),
    ("../main.py", "python"),
    ("archive.tar.gz", None),
])
def test_attachment_language_is_allowlisted_by_extension(filename, expected):
    from bot.services.programming.submissions import language_for_attachment

    assert language_for_attachment(filename) == expected


def test_code_runner_cog_registers_run_and_runner_configuration_commands():
    from bot.cogs.code_runner import CodeRunner

    commands = {command.name for command in CodeRunner.__cog_commands__}

    assert "run" in commands
    assert "runner" in commands
