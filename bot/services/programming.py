"""Pure helpers for package metadata and guild-scoped code snippets."""
from __future__ import annotations

import copy
import re
from urllib.parse import quote, urlsplit

MAX_SNIPPET_LENGTH = 4000
MAX_SNIPPETS_PER_GUILD = 50
MAX_SNIPPETS_PER_USER = 10
SNIPPET_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$", re.IGNORECASE)
NPM_NAME_RE = re.compile(
    r"^(?:@[a-z0-9][a-z0-9._~-]{0,213}/)?[a-z0-9][a-z0-9._~-]{0,213}$",
    re.IGNORECASE,
)


def _snippets(settings: dict) -> dict:
    if not isinstance(settings, dict):
        raise ValueError("Guild settings must be a mapping.")
    records = settings.setdefault("snippets", {})
    if not isinstance(records, dict):
        raise ValueError("Stored snippets are malformed.")
    return records


def _snippet_name(name: str) -> str:
    normalised = name.strip().lower()
    if not SNIPPET_NAME_RE.fullmatch(normalised):
        raise ValueError("Snippet names must be 1–32 characters: letters, numbers, _ or -.")
    return normalised


def save_snippet(settings: dict, name: str, content: str, owner_id: int, language: str = "text") -> dict:
    """Create or update a guild snippet, enforcing ownership and quotas."""
    key = _snippet_name(name)
    if type(owner_id) is not int or owner_id <= 0:
        raise ValueError("A valid owner ID is required.")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Snippet content cannot be empty.")
    if len(content) > MAX_SNIPPET_LENGTH:
        raise ValueError(f"Snippet content exceeds {MAX_SNIPPET_LENGTH} characters.")
    if not isinstance(language, str) or len(language.strip()) > 20:
        raise ValueError("Language labels must be 20 characters or fewer.")

    records = _snippets(settings)
    existing = records.get(key)
    if existing is not None and existing.get("owner_id") != owner_id:
        raise PermissionError("That snippet belongs to another member.")
    if existing is None:
        if len(records) >= MAX_SNIPPETS_PER_GUILD:
            raise ValueError(f"This server has reached its {MAX_SNIPPETS_PER_GUILD}-snippet limit.")
        owned = sum(1 for item in records.values() if item.get("owner_id") == owner_id)
        if owned >= MAX_SNIPPETS_PER_USER:
            raise ValueError(f"You have reached your {MAX_SNIPPETS_PER_USER}-snippet limit.")

    import time
    record = {
        "name": key,
        "content": content,
        "language": language.strip().lower() or "text",
        "owner_id": owner_id,
        "created_at": existing.get("created_at", int(time.time())) if existing else int(time.time()),
        "updated_at": int(time.time()),
    }
    records[key] = record
    return copy.deepcopy(record)


def get_snippet(settings: dict, name: str) -> dict | None:
    key = _snippet_name(name)
    record = _snippets(settings).get(key)
    return copy.deepcopy(record) if isinstance(record, dict) else None


def list_snippets(settings: dict) -> list[dict]:
    records = _snippets(settings)
    return [
        {"name": name, "owner_id": item.get("owner_id"), "language": item.get("language", "text")}
        for name, item in sorted(records.items())
        if isinstance(item, dict)
    ]


def delete_snippet(settings: dict, name: str, requester_id: int, can_manage: bool = False) -> bool:
    key = _snippet_name(name)
    records = _snippets(settings)
    record = records.get(key)
    if record is None:
        return False
    if record.get("owner_id") != requester_id and not can_manage:
        raise PermissionError("Only the snippet owner or a server manager can delete it.")
    del records[key]
    return True


def npm_registry_url(package: str) -> str:
    """Build a fixed-host npm registry URL after validating the package name."""
    name = package.strip()
    if len(name) > 214 or not NPM_NAME_RE.fullmatch(name):
        raise ValueError("Enter a valid npm package name (including @scope/name when needed).")
    return "https://registry.npmjs.org/" + quote(name, safe="@/")


def _https_url(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    return value[:300]


def parse_npm_metadata(data: dict) -> dict:
    """Extract a small, safe display model from npm registry metadata."""
    if not isinstance(data, dict):
        raise ValueError("Invalid npm registry response.")
    tags = data.get("dist-tags") if isinstance(data.get("dist-tags"), dict) else {}
    repository = data.get("repository")
    if isinstance(repository, dict):
        repository = repository.get("url")
    if isinstance(repository, str) and repository.startswith("git+"):
        repository = repository[4:]
    if isinstance(repository, str) and repository.endswith(".git"):
        repository = repository[:-4]
    license_value = data.get("license")
    if isinstance(license_value, dict):
        license_value = license_value.get("type")
    return {
        "name": str(data.get("name") or "Unknown package")[:214],
        "version": str(tags.get("latest") or "unknown")[:80],
        "description": str(data.get("description") or "No description.")[:1000],
        "license": str(license_value or "Not specified")[:100],
        "homepage": _https_url(data.get("homepage")),
        "repository": _https_url(repository),
    }
