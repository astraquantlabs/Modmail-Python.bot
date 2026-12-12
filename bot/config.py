"""All tunable settings live here. Secrets come from environment variables / a .env file."""
from __future__ import annotations

import os
from pathlib import Path

BOT_NAME = "Programming Bot"
ROOT = Path(__file__).resolve().parent.parent      # the folder that contains main.py


def _read_env_file(path: Path) -> dict:
    """Tiny .env parser (no extra package needed). Handles quotes, comments, spaces and a BOM."""
    out = {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.replace("export ", "").strip()
        val = val.strip().strip("\"'").strip()
        out[key] = val
    return out


# Look for .env next to main.py first, then in the folder the panel started us from, then one level up.
ENV_FILES = []
for _p in (ROOT / ".env", Path.cwd() / ".env", ROOT.parent / ".env"):
    if _p not in ENV_FILES:
        ENV_FILES.append(_p)
ENV_REPORT = []      # (path, exists, keys found) - shown if the token is missing
for _p in ENV_FILES:
    _vals = _read_env_file(_p) if _p.is_file() else {}
    ENV_REPORT.append((str(_p), _p.is_file(), sorted(k for k, v in _vals.items() if v)))
    for _k, _v in _vals.items():
        if _v and not os.environ.get(_k):
            os.environ[_k] = _v


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


TOKEN = next((os.environ[k].strip().strip("\"'") for k in ("DISCORD_TOKEN", "BOT_TOKEN", "TOKEN") if os.environ.get(k, "").strip()), "")
PREFIX = os.getenv("PREFIX", "!")
SETUP_PREFIX = "$"                      # only used by the owner command: $setup
# Bot owner: set OWNER_ID in .env (your Discord user ID). The server owner can always use $setup too.
OWNER_IDS: set[int] = set()
if _int("OWNER_ID", 0):
    OWNER_IDS.add(_int("OWNER_ID", 0))
INVITE = os.getenv("INVITE", "")
APPEAL_URL = os.getenv("APPEAL_URL", "")
DATA_FILE = Path(os.getenv("DATA_FILE", "data/pydis_data.json"))
if not DATA_FILE.is_absolute():
    DATA_FILE = ROOT / DATA_FILE
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "json").strip().lower()
SHARDING_ENABLED = os.getenv("SHARDING_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
SQLITE_FILE = Path(os.getenv("SQLITE_FILE", "data/pydis_data.sqlite3"))
if not SQLITE_FILE.is_absolute():
    SQLITE_FILE = ROOT / SQLITE_FILE
DISABLED_COGS = {c.strip() for c in os.getenv("DISABLED_COGS", "").split(",") if c.strip()}
SHUTDOWN_AFTER_HOURS = _int("SHUTDOWN_AFTER_HOURS", 0)
HOSTING_URL = os.getenv("HOSTING_URL", "")

# Optional code execution provider. Disabled by default; secrets are not exposed in diagnostics.
RUNNER_PROVIDER = os.getenv("RUNNER_PROVIDER", "disabled").strip().lower()
RUNNER_ENDPOINT = os.getenv("RUNNER_ENDPOINT", "").strip()
RUNNER_API_TOKEN = os.getenv("RUNNER_API_TOKEN", "").strip()
RUNNER_TIMEOUT = _int("RUNNER_TIMEOUT", 20)

COLOR = 0x4B8BBE
GREEN, RED, ORANGE, BLUE = 0x2ECC71, 0xE74C3C, 0xE67E22, 0x3498DB

# ---- moderation -------------------------------------------------------------
PURGE_SCAN = 500                        # messages scanned per channel when a kick deletes a user's messages
MAX_TIMEOUT = 28 * 86400                # Discord limit

# ---- automod ----------------------------------------------------------------
SPAM_COUNT, SPAM_SECONDS = 6, 5         # 6 messages in 5s -> timeout
MENTION_LIMIT = 6                       # mentions in one message -> timeout
RAID_WINDOW, RAID_CHANNELS = 20, 3      # same text in 3 channels within 20s (newcomers only) -> ban
NEWCOMER_HOURS = 72                     # members who joined less than this long ago count as "newcomers"
NUKE_COUNT, NUKE_SECONDS = 3, 10        # anti-nuke: 3 destructive actions in 10s -> ban

LINK_WHITELIST = {"python.org", "pythondiscord.com", "github.com", "pypi.org", "peps.python.org",
                  "docs.python.org", "discordpy.readthedocs.io", "stackoverflow.com", "gist.github.com"}

# File types members may upload (everything else is removed by automod). From Tortoise's list.
ALLOWED_EXTENSIONS = {
    "aif", "mid", "midi", "mp3", "mpa", "ogg", "wav", "wma",
    "bmp", "gif", "jpg", "jpeg", "png", "svg", "tif", "tiff", "webp",
    "3g2", "3gp", "avi", "h264", "mkv", "mov", "qt", "mp4", "m4v", "mpg", "m2v", "mp2", "mpe", "mpeg",
    "mpv", "ogv", "webm", "wmv",
    "doc", "docx", "odt", "pdf", "rtf", "txt",
}

# Automod features that can be switched on/off per server with !automod toggle
AUTOMOD_FEATURES = ("links", "spam", "mentions", "files", "raid", "everyone", "duplicates", "caps", "emoji",
                    "formatting", "words", "phishing", "secrets", "joinraid")

# Everything below is ON by default and needs no setup. Tune the numbers here if you want.
DUP_COUNT, DUP_SECONDS = 4, 30           # same message 4 times in 30s
EMOJI_LIMIT = 15                         # emojis in one message
CAPS_MIN_LETTERS, CAPS_RATIO = 15, 0.7   # 70%+ capitals in a message of 15+ letters
NEWLINE_LIMIT = 25                       # line breaks in one message (not counted inside code blocks)
STRIKE_WINDOW = 1800                     # strikes expire after 30 minutes
STRIKE_STEPS = ((3, 600), (5, 3600), (8, 86400))   # (strikes, timeout seconds): 3 -> 10m, 5 -> 1h, 8 -> 24h
JOIN_COUNT, JOIN_SECONDS = 8, 15         # join-raid: 8 joins in 15s switches raid protection on
RAID_MODE_MINUTES = 10                   # ...for 10 minutes
YOUNG_ACCOUNT_DAYS = 7                   # during raid protection accounts younger than this are kicked

# ---- rules (merged: Developers Home website rules + the extra rules from the old app.py) ----------
RULES = [
    ("Respect every member", "Treat people respectfully. Harassment, hate speech, threats, discrimination and personal attacks are not acceptable."),
    ("Keep discussions relevant", "Use channels for their intended topics. Avoid flooding, repeated messages and disruptive off-topic content."),
    ("No spam or unsolicited advertising", "Do not mass-mention, spam links, or promote products, servers or services without permission."),
    ("Share safe and lawful content", "Do not share malware, stolen data, credential dumps or instructions intended to harm others. No NSFW, gore or disturbing content."),
    ("Protect privacy and credentials", "Never post passwords, API keys, Discord bot tokens, private messages or someone else's personal information."),
    ("Ask and answer constructively", "Provide context when asking for help. When helping, explain clearly and do not mock beginners."),
    ("Respect intellectual property", "Credit original authors. Do not claim another person's work as your own or distribute pirated material."),
    ("Follow staff instructions", "Staff may act to keep the server safe and organised. Use modmail or the appeal link to appeal decisions."),
    ("Use English", "Keep public discussion in English so everyone can understand it and moderators can act on it."),
    ("No cheating or ToS-breaking help", "Do not ask for or offer help with cheating, hacking or breaking a platform's Terms of Service."),
]


def validate_configuration(environ=None) -> list[str]:
    """Return actionable startup configuration errors without exposing secrets.

    ``environ`` is injectable so validation can be tested without mutating the
    process environment. Runtime settings retain their existing defaults.
    """
    from urllib.parse import urlsplit

    values = os.environ if environ is None else environ
    errors: list[str] = []

    token = next(
        (str(values.get(key, "")).strip().strip("\"'") for key in
         ("DISCORD_TOKEN", "BOT_TOKEN", "TOKEN") if str(values.get(key, "")).strip()),
        "",
    )
    if not token or token.lower() in {"your_bot_token_here", "paste_your_token_here"}:
        errors.append("DISCORD_TOKEN is missing or still contains a setup placeholder.")

    owner_id = str(values.get("OWNER_ID", "")).strip()
    if owner_id and (not owner_id.isdecimal() or int(owner_id) <= 0):
        errors.append("OWNER_ID must be a positive Discord user ID containing digits only.")

    prefix = str(values.get("PREFIX", "!")).strip()
    if not prefix:
        errors.append("PREFIX cannot be empty or whitespace.")

    sharding_enabled = str(values.get("SHARDING_ENABLED", "false")).strip().lower()
    if sharding_enabled not in {"1", "true", "yes", "on", "0", "false", "no", "off", ""}:
        errors.append("SHARDING_ENABLED must be a boolean: true/false, yes/no, on/off or 1/0.")

    backend = str(values.get("STORAGE_BACKEND", "json")).strip().lower()
    if backend not in {"json", "sqlite"}:
        errors.append("STORAGE_BACKEND must be either 'json' or 'sqlite'.")

    shutdown_hours = str(values.get("SHUTDOWN_AFTER_HOURS", "0")).strip()
    try:
        if int(shutdown_hours) < 0:
            raise ValueError
    except ValueError:
        errors.append("SHUTDOWN_AFTER_HOURS must be a whole number greater than or equal to 0.")

    for key in ("APPEAL_URL", "INVITE", "HOSTING_URL"):
        raw_url = str(values.get(key, "")).strip()
        if not raw_url:
            continue
        parsed = urlsplit(raw_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append(f"{key} must be a complete http:// or https:// URL.")

    for key, default in (("DATA_FILE", "data/pydis_data.json"), ("SQLITE_FILE", "data/pydis_data.sqlite3")):
        if not str(values.get(key, default)).strip():
            errors.append(f"{key} cannot be empty.")

    runner_provider = str(values.get("RUNNER_PROVIDER", "disabled")).strip().lower()
    if runner_provider not in {"disabled", "external", "self_hosted"}:
        errors.append("RUNNER_PROVIDER must be disabled, external or self_hosted.")

    runner_endpoint = str(values.get("RUNNER_ENDPOINT", "")).strip()
    if runner_endpoint:
        parsed_runner = urlsplit(runner_endpoint)
        if (parsed_runner.scheme.lower() != "https" or not parsed_runner.hostname
                or parsed_runner.username is not None or parsed_runner.password is not None
                or parsed_runner.query or parsed_runner.fragment):
            errors.append("RUNNER_ENDPOINT must be a clean HTTPS URL without credentials, query or fragment.")

    runner_token = str(values.get("RUNNER_API_TOKEN", "")).strip()
    if any(char.isspace() for char in runner_token):
        errors.append("RUNNER_API_TOKEN must not contain whitespace.")

    runner_timeout = str(values.get("RUNNER_TIMEOUT", "20")).strip()
    try:
        parsed_timeout = int(runner_timeout)
        if not 1 <= parsed_timeout <= 60:
            raise ValueError
    except ValueError:
        errors.append("RUNNER_TIMEOUT must be a whole number from 1 to 60 seconds.")

    return errors


def validate_storage_paths(storage_backend=None, data_file=None, sqlite_file=None) -> list[str]:
    """Create the selected storage directory and report unusable file paths."""
    from pathlib import Path

    backend = STORAGE_BACKEND if storage_backend is None else str(storage_backend).strip().lower()
    json_path = DATA_FILE if data_file is None else Path(data_file)
    sqlite_path = SQLITE_FILE if sqlite_file is None else Path(sqlite_file)
    active_path = sqlite_path if backend == "sqlite" else json_path
    errors: list[str] = []

    try:
        active_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        errors.append(f"Cannot create storage directory {active_path.parent}: {exc}")
        return errors

    if active_path.exists() and not active_path.is_file():
        errors.append(f"Storage path {active_path} exists but is not a regular file.")
    elif active_path.exists() and not os.access(active_path, os.R_OK | os.W_OK):
        errors.append(f"Storage file {active_path} must be readable and writable by the bot process.")

    if backend == "sqlite" and json_path.exists():
        if not json_path.is_file() or not os.access(json_path, os.R_OK):
            errors.append(f"Legacy JSON import file {json_path} must be a readable regular file.")

    return errors



def build_execution_provider(session, environ=None):
    """Build the optional execution provider without making runner setup mandatory.

    Returns ``(provider, status)``. Status is safe for diagnostics and never
    contains the configured token or other secret values.
    """
    values = os.environ if environ is None else environ
    provider_type = str(values.get("RUNNER_PROVIDER", "disabled")).strip().lower()
    if provider_type == "disabled":
        return None, "disabled"
    if provider_type not in {"external", "self_hosted"}:
        return None, "invalid_configuration"
    endpoint = str(values.get("RUNNER_ENDPOINT", "")).strip()
    if not endpoint:
        return None, "missing_endpoint"
    token = str(values.get("RUNNER_API_TOKEN", "")).strip()
    if not token:
        return None, "missing_credentials"
    if len(token) < 32:
        return None, "invalid_credentials"
    try:
        timeout = int(str(values.get("RUNNER_TIMEOUT", "20")).strip())
    except (TypeError, ValueError):
        return None, "invalid_configuration"
    if not 1 <= timeout <= 60:
        return None, "invalid_configuration"
    try:
        if provider_type == "self_hosted":
            from bot.services.programming.providers.self_hosted import SelfHostedRunnerProvider
            provider = SelfHostedRunnerProvider(session, endpoint, token, timeout)
        else:
            from bot.services.programming.providers.external import ExternalAPIProvider
            provider = ExternalAPIProvider(session, endpoint, token, timeout)
    except ValueError:
        return None, "invalid_configuration"
    return provider, "ready"
