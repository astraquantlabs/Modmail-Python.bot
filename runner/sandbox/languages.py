"""Fixed, allowlisted language-to-image mappings."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class LanguageSpec:
    language: str
    image: str
    adapter_command: tuple[str, ...]


_ADAPTER = ("python3", "/opt/runner/adapter.py")
_LANGUAGE_SPECS = {
    name: LanguageSpec(name, f"programming-runner-{name}:v1", _ADAPTER)
    for name in ("python", "javascript", "c", "cpp", "java")
}
_CONTAINER_NAME = re.compile(r"^programming-runner-[a-f0-9]{32}$")


def get_language_spec(language: str) -> LanguageSpec:
    try:
        return _LANGUAGE_SPECS[language]
    except (KeyError, TypeError) as exc:
        raise ValueError("Unsupported programming language.") from exc


def build_container_command(language: str, container_name: str, source: str, stdin: str) -> list[str]:
    """Build a fixed Docker invocation; source and stdin are sent over stdin as JSON."""
    spec = get_language_spec(language)
    if not isinstance(container_name, str) or not _CONTAINER_NAME.fullmatch(container_name):
        raise ValueError("Invalid execution container identifier.")
    if not isinstance(source, str) or not isinstance(stdin, str):
        raise ValueError("Source and stdin must be text.")
    return [
        "docker", "run", "--rm", "--interactive", "--pull=never", "--name", container_name,
        "--network", "none", "--memory", "512m" if language == "java" else "256m",
        "--memory-swap", "512m" if language == "java" else "256m",
        "--cpus", "1", "--pids-limit", "64", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
        "--user", "10001:10001", "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777",
        "--tmpfs", "/work:rw,exec,nosuid,nodev,size=32m,mode=1777", "--workdir", "/work",
        spec.image, *spec.adapter_command,
    ]


LANGUAGE_SPECS = dict(_LANGUAGE_SPECS)
