"""Safe, non-executing source checks for the programming toolkit."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from typing import Optional

MAX_SOURCE_LENGTH = 10_000
MAX_JSON_DEPTH = 100

_LANGUAGE_ALIASES = {
    "py": "python",
    "python": "python",
    "json": "json",
}


@dataclass(frozen=True)
class AnalysisResult:
    language: str
    status: str
    engine: str
    message: str
    line: Optional[int] = None
    column: Optional[int] = None


def _normalise_language(language: str) -> str:
    return _LANGUAGE_ALIASES.get(language.strip().lower(), language.strip().lower())


def _reject_nonstandard_json_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON constant: {value}.")


def _check_json_depth(source: str) -> None:
    depth = 0
    in_string = False
    escaped = False
    for character in source:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError(f"JSON nesting exceeds the maximum depth of {MAX_JSON_DEPTH}.")
        elif character in "]}":
            depth = max(0, depth - 1)


def _load_strict_json(source: str):
    _check_json_depth(source)
    return json.loads(source, parse_constant=_reject_nonstandard_json_constant)


def analyze_source(language: str, source: str) -> AnalysisResult:
    """Validate supported formats without executing submitted source code."""
    if not isinstance(source, str):
        raise ValueError("Source must be text.")
    if len(source) > MAX_SOURCE_LENGTH:
        raise ValueError(f"Source exceeds the maximum of {MAX_SOURCE_LENGTH} characters.")

    selected = _normalise_language(language)
    if selected == "python":
        try:
            ast.parse(source)
        except SyntaxError as exc:
            return AnalysisResult(
                language=selected,
                status="invalid",
                engine="ast",
                message=exc.msg,
                line=exc.lineno,
                column=exc.offset,
            )
        except RecursionError:
            return AnalysisResult(selected, "invalid", "ast", "Source nesting is too deep to analyse.")
        return AnalysisResult(selected, "valid", "ast", "Python syntax is valid.")

    if selected == "json":
        try:
            _load_strict_json(source)
        except json.JSONDecodeError as exc:
            return AnalysisResult(
                language=selected,
                status="invalid",
                engine="json",
                message=exc.msg,
                line=exc.lineno,
                column=exc.colno,
            )
        except (ValueError, RecursionError) as exc:
            return AnalysisResult(
                selected,
                "invalid",
                "json",
                str(exc) or "JSON nesting is too deep to analyse.",
            )
        return AnalysisResult(selected, "valid", "json", "JSON is valid.")

    return AnalysisResult(
        language=selected or "unknown",
        status="unsupported",
        engine="none",
        message="A reliable local syntax parser is not available for this language yet.",
    )


def format_json(source: str) -> str:
    """Pretty-print strict JSON; never evaluate or execute input."""
    if not isinstance(source, str):
        raise ValueError("JSON source must be text.")
    if len(source) > MAX_SOURCE_LENGTH:
        raise ValueError(f"Source exceeds the maximum of {MAX_SOURCE_LENGTH} characters.")
    try:
        value = _load_strict_json(source)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{exc.msg} (line {exc.lineno}, column {exc.colno})") from exc
    except (ValueError, RecursionError) as exc:
        raise ValueError(str(exc) or "JSON nesting is too deep to format.") from exc
    return json.dumps(value, ensure_ascii=False, indent=2)


def python_outline(source: str) -> dict[str, list[str]]:
    """Return top-level imports, classes and functions without executing source."""
    if not isinstance(source, str):
        raise ValueError("Source must be text.")
    if len(source) > MAX_SOURCE_LENGTH:
        raise ValueError(f"Source exceeds the maximum of {MAX_SOURCE_LENGTH} characters.")
    tree = ast.parse(source)
    outline = {"imports": [], "classes": [], "functions": []}
    for node in tree.body:
        if isinstance(node, ast.Import):
            outline["imports"].extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            outline["imports"].extend(f"{module}.{alias.name}".strip(".") for alias in node.names)
        elif isinstance(node, ast.ClassDef):
            outline["classes"].append(node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            outline["functions"].append(node.name)
    return outline
