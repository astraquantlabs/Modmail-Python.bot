"""Static Python source validation helpers."""
from __future__ import annotations

import ast
from dataclasses import dataclass


@dataclass(frozen=True)
class SyntaxResult:
    valid: bool
    message: str | None = None
    line: int | None = None
    offset: int | None = None


def validate_python(source: str) -> SyntaxResult:
    """Parse Python source without executing it."""
    try:
        ast.parse(source)
    except SyntaxError as exc:
        return SyntaxResult(
            valid=False,
            message=f"SyntaxError: {exc.msg}",
            line=exc.lineno,
            offset=exc.offset,
        )
    return SyntaxResult(valid=True)
