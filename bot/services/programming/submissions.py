"""Safe parsing and validation for explicit code-runner submissions."""
from __future__ import annotations

import re

from bot.services.programming.providers.base import SUPPORTED_LANGUAGES

MAX_SOURCE_BYTES = 32 * 1024
MAX_STDIN_BYTES = 16 * 1024
MAX_ATTACHMENT_BYTES = MAX_SOURCE_BYTES
_ATTACHMENT_LANGUAGES = {
    ".py": "python",
    ".js": "javascript",
    ".c": "c",
    ".cpp": "cpp",
    ".java": "java",
}
_CODE_BLOCK = re.compile(
    r"\s*```(?P<language>[A-Za-z0-9_+#-]+)[ \t]*\r?\n"
    r"(?P<source>(?:(?!```)[\s\S])*?)\r?\n?```[ \t]*\s*"
)


def parse_code_block(content: str) -> tuple[str, str] | None:
    """Accept exactly one allowlisted fenced block occupying the whole message."""
    if not isinstance(content, str):
        return None
    match = _CODE_BLOCK.fullmatch(content)
    if match is None:
        return None
    language = match.group("language").lower()
    if language not in SUPPORTED_LANGUAGES:
        return None
    return language, match.group("source")


def validate_submission(language: str, source: str, stdin: str = "") -> tuple[str, str]:
    """Validate a source unit against global byte ceilings without executing it."""
    if not isinstance(language, str) or language not in SUPPORTED_LANGUAGES:
        raise ValueError("Unsupported programming language.")
    if not isinstance(source, str) or not isinstance(stdin, str):
        raise ValueError("Source code and standard input must be text.")
    if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise ValueError("Submitted source code exceeds the 32 KB limit.")
    if len(stdin.encode("utf-8")) > MAX_STDIN_BYTES:
        raise ValueError("Submitted standard input exceeds the 16 KB limit.")
    return source, stdin


def language_for_attachment(filename: str) -> str | None:
    """Return the allowlisted source language for one supported file extension."""
    if not isinstance(filename, str):
        return None
    suffix = filename.rsplit("/", 1)[-1].rsplit(".", 1)
    extension = f".{suffix[-1].lower()}" if len(suffix) == 2 else ""
    return _ATTACHMENT_LANGUAGES.get(extension)
