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
    """Validate Python compilation scope without executing submitted source."""
    try:
        ast.parse(source)
        # compile() checks contextual errors (for example, a top-level return).
        # The returned code object is deliberately discarded and never executed.
        compile(source, "<submitted>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        return SyntaxResult(
            valid=False,
            message=f"SyntaxError: {exc.msg}",
            line=exc.lineno,
            offset=exc.offset,
        )
    return SyntaxResult(valid=True)
