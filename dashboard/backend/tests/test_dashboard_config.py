import pytest

from dashboard.backend.app.config import DashboardConfigurationError, DashboardSettings


def valid_environment(**overrides):
    values = {
        "DASHBOARD_ENABLED": "true",
        "DASHBOARD_ENV": "development",
        "DASHBOARD_PUBLIC_URL": "http://localhost:5173",
        "DISCORD_CLIENT_ID": "123456789012345678",
        "DISCORD_CLIENT_SECRET": "discord-oauth-client-secret",
        "DISCORD_REDIRECT_URI": "http://localhost:5173/auth/discord/callback",
        "SESSION_SECRET": "s" * 48,
        "CSRF_SECRET": "c" * 48,
        "OWNER_ID": "123456789012345678",
    }
    values.update(overrides)
    return values


def test_dashboard_is_disabled_by_default_without_changing_bot_installations():
    settings = DashboardSettings.from_env({})

    assert settings.enabled is False
    assert settings.discord_client_id == ""
    assert settings.discord_client_secret == ""


def test_enabled_dashboard_loads_per_installation_oauth_and_session_secrets():
    settings = DashboardSettings.from_env(valid_environment())

    assert settings.enabled is True
    assert settings.discord_client_id == "123456789012345678"
    assert settings.discord_redirect_uri.endswith("/auth/discord/callback")
    assert settings.owner_id == 123456789012345678


def test_enabled_dashboard_rejects_missing_oauth_or_session_secrets():
    values = valid_environment(DISCORD_CLIENT_SECRET="", SESSION_SECRET="")

    with pytest.raises(DashboardConfigurationError) as error:
        DashboardSettings.from_env(values)

    assert "DISCORD_CLIENT_SECRET" in str(error.value)
    assert "SESSION_SECRET" in str(error.value)
    assert "discord-oauth-client-secret" not in str(error.value)


def test_dashboard_rejects_redirect_uri_on_a_different_origin():
    values = valid_environment(
        DISCORD_REDIRECT_URI="https://attacker.example/auth/discord/callback"
    )

    with pytest.raises(DashboardConfigurationError, match="same origin"):
        DashboardSettings.from_env(values)


def test_production_dashboard_requires_https_urls():
    values = valid_environment(
        DASHBOARD_ENV="production",
        DASHBOARD_PUBLIC_URL="http://dashboard.example.test",
        DISCORD_REDIRECT_URI="http://dashboard.example.test/auth/discord/callback",
    )

    with pytest.raises(DashboardConfigurationError, match="HTTPS"):
        DashboardSettings.from_env(values)


def test_dashboard_rejects_short_session_and_csrf_secrets():
    values = valid_environment(SESSION_SECRET="short", CSRF_SECRET="also-short")

    with pytest.raises(DashboardConfigurationError) as error:
        DashboardSettings.from_env(values)

    assert "SESSION_SECRET" in str(error.value)
    assert "CSRF_SECRET" in str(error.value)


def test_dashboard_rejects_non_numeric_port_with_configuration_error():
    with pytest.raises(DashboardConfigurationError, match="DASHBOARD_PORT"):
        DashboardSettings.from_env(valid_environment(DASHBOARD_PORT="not-a-port"))

@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:99999",
        "http://localhost:not-a-port",
        "https://dashboard.example.test:70000",
    ],
)
def test_dashboard_rejects_invalid_url_ports(url):
    values = valid_environment(
        DASHBOARD_PUBLIC_URL=url,
        DISCORD_REDIRECT_URI=url + "/auth/discord/callback",
    )

    with pytest.raises(DashboardConfigurationError, match="valid"):
        DashboardSettings.from_env(values)

def test_dashboard_reads_existing_bot_token_only_from_private_environment():
    settings = DashboardSettings.from_env(valid_environment(DISCORD_TOKEN="private-bot-token"))

    assert settings.bot_token == "private-bot-token"
    assert "private-bot-token" not in repr(settings)

def test_dashboard_mode_defaults_to_integrated_and_supports_standalone():
    integrated = DashboardSettings.from_env(valid_environment())
    standalone = DashboardSettings.from_env(valid_environment(DASHBOARD_MODE="standalone"))

    assert integrated.mode == "integrated"
    assert standalone.mode == "standalone"


def test_dashboard_rejects_unknown_mode():
    with pytest.raises(DashboardConfigurationError, match="DASHBOARD_MODE"):
        DashboardSettings.from_env(valid_environment(DASHBOARD_MODE="cluster"))


def test_dashboard_accepts_private_postgresql_database_url_without_exposing_it():
    database_url = "postgresql://dashboard:private-password@db.example.test:5432/control_plane"
    settings = DashboardSettings.from_env(
        valid_environment(DASHBOARD_DATABASE_URL=database_url)
    )

    assert settings.database_url == database_url
    assert "private-password" not in repr(settings)


def test_dashboard_rejects_non_postgresql_database_url():
    with pytest.raises(DashboardConfigurationError, match="PostgreSQL"):
        DashboardSettings.from_env(
            valid_environment(DASHBOARD_DATABASE_URL="sqlite:///tmp/dashboard.sqlite3")
        )


def test_dashboard_accepts_configurable_postgresql_table_namespace():
    settings = DashboardSettings.from_env(
        valid_environment(
            DASHBOARD_DATABASE_URL="postgresql://user:pass@db.example.test/dashboard",
            DASHBOARD_DATABASE_TABLE_PREFIX="tenant_alpha",
        )
    )

    assert settings.database_table_prefix == "tenant_alpha"


@pytest.mark.parametrize("prefix", ["", "1tenant", "UpperCase", "tenant-name", "x" * 32])
def test_dashboard_rejects_invalid_postgresql_table_namespace(prefix):
    with pytest.raises(DashboardConfigurationError, match="DASHBOARD_DATABASE_TABLE_PREFIX"):
        DashboardSettings.from_env(
            valid_environment(
                DASHBOARD_DATABASE_URL="postgresql://user:pass@db.example.test/dashboard",
                DASHBOARD_DATABASE_TABLE_PREFIX=prefix,
            )
        )
