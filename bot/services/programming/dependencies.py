"""Dependency manifest inspection without installing or resolving packages."""
from __future__ import annotations

import re
from dataclasses import dataclass

_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)")


@dataclass(frozen=True)
class DependencyReport:
    dependencies: tuple[str, ...]
    message: str = ""


def analyze_dependencies(filename: str, content: str) -> DependencyReport:
    """Extract declared dependency names from requirements.txt or pyproject.toml."""
    if not isinstance(content, str):
        return DependencyReport((), "Manifest must be text no larger than 128 KB.")
    try:
        content_size = len(content.encode("utf-8"))
    except UnicodeEncodeError:
        return DependencyReport((), "Manifest must contain valid UTF-8 text.")
    if content_size > 128 * 1024:
        return DependencyReport((), "Manifest must be text no larger than 128 KB.")
    name = str(filename).rsplit("/", 1)[-1].lower()
    found: set[str] = set()
    if name == "requirements.txt":
        for raw in content.splitlines():
            line = raw.strip()
            if not line or line.startswith(("#", "-", "http://", "https://")):
                continue
            match = _NAME.match(line)
            if match:
                found.add(match.group(1).replace("_", "-").lower())
        return DependencyReport(tuple(sorted(found)))
    if name != "pyproject.toml":
        return DependencyReport((), "Supported manifests are requirements.txt and pyproject.toml.")
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            return DependencyReport((), "TOML parsing on Python 3.10 requires the optional tomli package.")
    try:
        data = tomllib.loads(content)
    except (ValueError, TypeError) as exc:
        return DependencyReport((), f"Invalid pyproject.toml: {str(exc)[:180]}")
    project = data.get("project", {})
    if isinstance(project, dict):
        for entry in project.get("dependencies", []):
            match = _NAME.match(str(entry))
            if match:
                found.add(match.group(1).replace("_", "-").lower())
        optional = project.get("optional-dependencies", {})
        if isinstance(optional, dict):
            for entries in optional.values():
                if isinstance(entries, list):
                    for entry in entries:
                        match = _NAME.match(str(entry))
                        if match:
                            found.add(match.group(1).replace("_", "-").lower())
    tool = data.get("tool", {})
    poetry = tool.get("poetry", {}).get("dependencies", {}) if isinstance(tool, dict) else {}
    if isinstance(poetry, dict):
        found.update(str(key).replace("_", "-").lower() for key in poetry if key.lower() != "python")
    return DependencyReport(tuple(sorted(found)))
