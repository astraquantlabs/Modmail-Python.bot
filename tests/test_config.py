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



def test_runner_configuration_defaults_to_disabled():
    from bot.config import build_execution_provider

    provider, status = build_execution_provider(object(), {"DISCORD_TOKEN": "secret"})

    assert provider is None
    assert status == "disabled"


@pytest.mark.parametrize("provider_type", ["external", "self_hosted"])
def test_runner_configuration_builds_selected_provider(provider_type):
    from bot.config import build_execution_provider
    from bot.services.programming.providers.external import ExternalAPIProvider
    from bot.services.programming.providers.self_hosted import SelfHostedRunnerProvider

    provider, status = build_execution_provider(object(), {
        "RUNNER_PROVIDER": provider_type,
        "RUNNER_ENDPOINT": "https://runner.example.test",
        "RUNNER_API_TOKEN": "runner-secret-token-0123456789abcdef",
        "RUNNER_TIMEOUT": "12",
    })

    assert status == "ready"
    expected = SelfHostedRunnerProvider if provider_type == "self_hosted" else ExternalAPIProvider
    assert isinstance(provider, expected)
    assert provider.timeout == 12


def test_self_hosted_runner_without_token_is_disabled_with_safe_status():
    from bot.config import build_execution_provider

    provider, status = build_execution_provider(object(), {
        "RUNNER_PROVIDER": "self_hosted",
        "RUNNER_ENDPOINT": "https://runner.example.test",
    })

    assert provider is None
    assert status == "missing_credentials"


@pytest.mark.parametrize("provider_type", ["unknown", "docker", ""])
def test_configuration_rejects_unknown_runner_provider(provider_type):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "RUNNER_PROVIDER": provider_type,
    })

    assert any("RUNNER_PROVIDER" in error for error in errors)


@pytest.mark.parametrize("timeout", ["0", "-1", "abc", "61", "1.5"])
def test_configuration_rejects_invalid_runner_timeout(timeout):
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "RUNNER_TIMEOUT": timeout,
    })

    assert any("RUNNER_TIMEOUT" in error for error in errors)


def test_configuration_rejects_insecure_runner_endpoint():
    errors = validate_configuration({
        "DISCORD_TOKEN": "secret-token",
        "RUNNER_PROVIDER": "self_hosted",
        "RUNNER_ENDPOINT": "http://runner.internal:8080",
    })

    assert any("RUNNER_ENDPOINT" in error for error in errors)


def test_runner_diagnostics_do_not_expose_token():
    from bot.config import build_execution_provider

    provider, status = build_execution_provider(object(), {
        "RUNNER_PROVIDER": "self_hosted",
        "RUNNER_ENDPOINT": "https://runner.example.test",
        "RUNNER_API_TOKEN": "very-secret-runner-token-0123456789abcdef",
    })

    assert status == "ready"
    assert "very-secret-runner-token-0123456789abcdef" not in repr(provider)


def test_self_hosted_runner_with_short_token_is_disabled():
    from bot.config import build_execution_provider

    provider, status = build_execution_provider(object(), {
        "RUNNER_PROVIDER": "self_hosted",
        "RUNNER_ENDPOINT": "https://runner.example.test",
        "RUNNER_API_TOKEN": "too-short",
    })

    assert provider is None
    assert status == "invalid_credentials"
