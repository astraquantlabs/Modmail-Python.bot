"""Stable request/result contract shared by execution providers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


SUPPORTED_LANGUAGES = frozenset({"python", "javascript", "c", "cpp", "java"})
EXECUTION_STATUSES = frozenset({
    "completed", "compile_error", "runtime_error", "timeout", "resource_limit", "failed"
})


@dataclass(frozen=True)
class ExecutionRequest:
    language: str
    source: str
    stdin: str = ""


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    stdout: str
    stderr: str
    duration_ms: int | None
    exit_code: int | None


class ProviderError(Exception):
    """A safe, user-displayable execution-provider failure."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class ExecutionProvider(Protocol):
    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        """Submit one source unit and return a normalized result."""
