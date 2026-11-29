"""Optional Black-backed Python formatting."""
from __future__ import annotations

import importlib.util
from dataclasses import dataclass


@dataclass(frozen=True)
class FormatResult:
    formatted: bool
    source: str
    message: str | None = None


def format_python(source: str) -> FormatResult:
    """Format Python source when the optional Black package is installed."""
    if importlib.util.find_spec("black") is None:
        return FormatResult(
            formatted=False,
            source=source,
            message="Python formatting is unavailable because the optional Black package is not installed.",
        )
    try:
        import black

        formatted_source = black.format_str(source, mode=black.Mode())
    except Exception as exc:
        return FormatResult(
            formatted=False,
            source=source,
            message=f"Black could not format this source: {exc}",
        )
    return FormatResult(formatted=True, source=formatted_source)
