import pytest

from bot.config import validate_configuration


def test_configuration_accepts_token_alias_and_supported_defaults():
    errors = validate_configuration({"BOT_TOKEN": "secret-token"})

    assert errors == []


@pytest.mark.parametrize("token", ["", "your_bot_token_here", "paste_your_token_here"])
def test_configuration_rejects_missing_or_placeholder_tokens(token):
    errors = validate_configuration({"DISCORD_TOKEN": token})

    assert any("DISCORD_TOKEN" in error for error in errors)


@pytest.mark.parametrize("backend", ["postgres", "SQLite3", ""])
def test_configuration_rejects_unsupported_storage_backend(backend):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "STORAGE_BACKEND": backend,
    })

    assert any("STORAGE_BACKEND" in error for error in errors)


@pytest.mark.parametrize("owner_id", ["abc", "0", "-1", "12.5"])
def test_configuration_rejects_invalid_owner_ids(owner_id):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "OWNER_ID": owner_id,
    })

    assert any("OWNER_ID" in error for error in errors)


@pytest.mark.parametrize("hours", ["invalid", "-1", "1.5"])
def test_configuration_rejects_invalid_shutdown_hours(hours):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "SHUTDOWN_AFTER_HOURS": hours,
    })

    assert any("SHUTDOWN_AFTER_HOURS" in error for error in errors)


def test_configuration_rejects_empty_prefix():
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "PREFIX": "   ",
    })

    assert any("PREFIX" in error for error in errors)


@pytest.mark.parametrize("url", ["discord.gg/invite", "ftp://example.com", "https://"])
def test_configuration_rejects_malformed_optional_urls(url):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "APPEAL_URL": url,
    })

    assert any("APPEAL_URL" in error for error in errors)


def test_configuration_accepts_valid_optional_values():
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "OWNER_ID": "123456789012345678",
        "PREFIX": "?",
        "STORAGE_BACKEND": "sqlite",
        "SHUTDOWN_AFTER_HOURS": "24",
        "APPEAL_URL": "https://example.com/appeal",
        "INVITE": "https://discord.gg/example",
        "HOSTING_URL": "https://panel.example.com",
    })

    assert errors == []


def test_storage_preflight_creates_missing_data_directory(tmp_path):
    from bot.config import validate_storage_paths

    data_file = tmp_path / "new" / "nested" / "state.json"
    errors = validate_storage_paths("json", data_file, tmp_path / "unused.sqlite3")

    assert errors == []
    assert data_file.parent.is_dir()


def test_storage_preflight_rejects_a_directory_as_the_data_file(tmp_path):
    from bot.config import validate_storage_paths

    data_file = tmp_path / "state.json"
    data_file.mkdir()

    errors = validate_storage_paths("json", data_file, tmp_path / "unused.sqlite3")

    assert any("not a regular file" in error for error in errors)


def test_storage_preflight_rejects_unreadable_legacy_json_path(tmp_path):
    from bot.config import validate_storage_paths

    legacy_file = tmp_path / "legacy.json"
    legacy_file.mkdir()
    errors = validate_storage_paths("sqlite", legacy_file, tmp_path / "state.sqlite3")

    assert any("Legacy JSON import file" in error for error in errors)


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", "TRUE"])
def test_configuration_accepts_enabled_sharding_values(value):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "SHARDING_ENABLED": value,
    })
    assert errors == []


@pytest.mark.parametrize("value", ["0", "false", "no", "off", ""])
def test_configuration_accepts_disabled_sharding_values(value):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "SHARDING_ENABLED": value,
    })
    assert errors == []


@pytest.mark.parametrize("value", ["sometimes", "enabled", "2"])
def test_configuration_rejects_invalid_sharding_values(value):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "SHARDING_ENABLED": value,
    })
    assert any("SHARDING_ENABLED" in error for error in errors)
