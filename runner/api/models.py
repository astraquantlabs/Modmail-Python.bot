"""Strict request validation for the runner HTTP boundary."""
from __future__ import annotations

from dataclasses import dataclass

from bot.services.programming.providers.base import SUPPORTED_LANGUAGES

MAX_SOURCE_BYTES = 32 * 1024
MAX_STDIN_BYTES = 16 * 1024


@dataclass(frozen=True)
class ExecutePayload:
    language: str
    source: str
    stdin: str

    @classmethod
    def parse(cls, value: object) -> "ExecutePayload":
        if not isinstance(value, dict):
            raise ValueError("Request body must be a JSON object.")
        language = value.get("language")
        source = value.get("source")
        stdin = value.get("stdin", "")
        if not isinstance(language, str) or language not in SUPPORTED_LANGUAGES:
            raise ValueError("Unsupported programming language.")
        if not isinstance(source, str) or not isinstance(stdin, str):
            raise ValueError("Source and stdin must be strings.")
        if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
            raise OverflowError("Source exceeds the 32 KB limit.")
        if len(stdin.encode("utf-8")) > MAX_STDIN_BYTES:
            raise OverflowError("Standard input exceeds the 16 KB limit.")
        return cls(language=language, source=source, stdin=stdin)


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    stdout: str
    stderr: str
    duration_ms: int | None
    exit_code: int | None
