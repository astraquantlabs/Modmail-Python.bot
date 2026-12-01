"""Dashboard-only configuration; importing it never starts the bot or a server."""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from urllib.parse import urlsplit


class DashboardConfigurationError(ValueError):
    """Raised when an enabled dashboard has unsafe or incomplete configuration."""


def _is_https_or_local_http(url: str, *, production: bool) -> bool:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        # urlsplit raises for malformed ports and invalid IPv6 authorities.
        return False
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        return False
    if port is not None and not 1 <= port <= 65535:
        return False
    if production:
        return parsed.scheme == "https"
    return parsed.scheme == "https" or (
        parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    )


def _origin(url: str) -> tuple[str, str, int | None]:
    parsed = urlsplit(url)
    default_port = 443 if parsed.scheme == "https" else 80
    return parsed.scheme, (parsed.hostname or "").lower(), parsed.port or default_port


@dataclass(frozen=True)
class DashboardSettings:
    """Per-installation dashboard settings loaded exclusively from environment values."""

    enabled: bool = False
    environment: str = "development"
    mode: str = "integrated"
    host: str = "127.0.0.1"
    port: int = 8081
    public_url: str = ""
    discord_client_id: str = ""
    discord_client_secret: str = ""
    discord_redirect_uri: str = ""
    bot_token: str = field(default="", repr=False)
    session_secret: str = ""
    csrf_secret: str = ""
    database_url: str = field(default="", repr=False)
    database_table_prefix: str = "dashboard"
    owner_id: int | None = None

    @classmethod
    def from_env(cls, environ=None) -> "DashboardSettings":
        """Build settings from a mapping or the process environment.

        The dashboard is opt-in, preserving all existing bot-only installations.
        Secret values are never included in validation errors or repr output.
        """
        import os

        values = os.environ if environ is None else environ
        enabled_raw = str(values.get("DASHBOARD_ENABLED", "false")).strip().lower()
        if enabled_raw not in {"1", "true", "yes", "on", "0", "false", "no", "off", ""}:
            raise DashboardConfigurationError("DASHBOARD_ENABLED must be a boolean value.")
        enabled = enabled_raw in {"1", "true", "yes", "on"}
        environment = str(values.get("DASHBOARD_ENV", "development")).strip().lower()
        if environment not in {"development", "production", "test"}:
            raise DashboardConfigurationError("DASHBOARD_ENV must be development, test, or production.")
        mode = str(values.get("DASHBOARD_MODE", "integrated")).strip().lower()
        if enabled and mode not in {"integrated", "standalone"}:
            raise DashboardConfigurationError("DASHBOARD_MODE must be integrated or standalone.")

        def value(name: str) -> str:
            return str(values.get(name, "")).strip()

        owner_raw = value("OWNER_ID")
        if owner_raw and (not owner_raw.isdecimal() or int(owner_raw) <= 0):
            raise DashboardConfigurationError("OWNER_ID must be a positive Discord user ID.")
        owner_id = int(owner_raw) if owner_raw else None

        try:
            port = int(value("DASHBOARD_PORT") or "8081")
        except ValueError:
            raise DashboardConfigurationError("DASHBOARD_PORT must be an integer.") from None

        settings = cls(
            enabled=enabled,
            environment=environment,
            mode=mode,
            host=value("DASHBOARD_HOST") or "127.0.0.1",
            port=port,
            public_url=value("DASHBOARD_PUBLIC_URL").rstrip("/"),
            discord_client_id=value("DISCORD_CLIENT_ID"),
            discord_client_secret=value("DISCORD_CLIENT_SECRET"),
            discord_redirect_uri=value("DISCORD_REDIRECT_URI"),
            bot_token=value("DISCORD_TOKEN"),
            session_secret=value("SESSION_SECRET"),
            csrf_secret=value("CSRF_SECRET"),
            database_url=value("DASHBOARD_DATABASE_URL"),
            database_table_prefix=str(values.get("DASHBOARD_DATABASE_TABLE_PREFIX", "dashboard")).strip(),
            owner_id=owner_id,
        )
        if not 1 <= settings.port <= 65535:
            raise DashboardConfigurationError("DASHBOARD_PORT must be between 1 and 65535.")
        if not enabled:
            return settings
        if settings.database_url and not settings.database_url.startswith(("postgres://", "postgresql://")):
            raise DashboardConfigurationError("DASHBOARD_DATABASE_URL must be a PostgreSQL connection URL.")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", settings.database_table_prefix):
            raise DashboardConfigurationError("DASHBOARD_DATABASE_TABLE_PREFIX must start with a lowercase letter and contain at most 31 lowercase letters, digits or underscores.")

        required = (
            "DASHBOARD_PUBLIC_URL",
            "DISCORD_CLIENT_ID",
            "DISCORD_CLIENT_SECRET",
            "DISCORD_REDIRECT_URI",
            "SESSION_SECRET",
            "CSRF_SECRET",
        )
        missing = [name for name in required if not value(name)]
        if missing:
            raise DashboardConfigurationError(
                "Enabled dashboard is missing required settings: " + ", ".join(missing)
            )
        production = environment == "production"
        if not _is_https_or_local_http(settings.public_url, production=production):
            scheme_hint = "HTTPS" if production else "HTTPS or localhost HTTP"
            raise DashboardConfigurationError(
                f"DASHBOARD_PUBLIC_URL must be a valid {scheme_hint} URL without credentials, query, or fragment."
            )
        if not _is_https_or_local_http(settings.discord_redirect_uri, production=production):
            scheme_hint = "HTTPS" if production else "HTTPS or localhost HTTP"
            raise DashboardConfigurationError(
                f"DISCORD_REDIRECT_URI must be a valid {scheme_hint} URL without credentials, query, or fragment."
            )
        if _origin(settings.public_url) != _origin(settings.discord_redirect_uri):
            raise DashboardConfigurationError(
                "DISCORD_REDIRECT_URI must use the same origin as DASHBOARD_PUBLIC_URL."
            )
        if not settings.discord_client_id.isdecimal():
            raise DashboardConfigurationError("DISCORD_CLIENT_ID must contain digits only.")
        short_secrets = [
            name
            for name, secret in (
                ("SESSION_SECRET", settings.session_secret),
                ("CSRF_SECRET", settings.csrf_secret),
            )
            if len(secret.encode("utf-8")) < 32
        ]
        if short_secrets:
            raise DashboardConfigurationError(
                ", ".join(short_secrets)
                + " must each contain at least 32 bytes of random secret material."
            )
        return settings
