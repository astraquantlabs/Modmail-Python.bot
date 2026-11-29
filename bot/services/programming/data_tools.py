"""Bounded JSON/YAML and conservative regular-expression utilities."""
from __future__ import annotations
import json
import re
from dataclasses import dataclass

MAX_DATA_BYTES = 64 * 1024
MAX_REGEX_LENGTH = 200
MAX_REGEX_SAMPLE = 256

@dataclass(frozen=True)
class DataFormatResult:
    available: bool
    valid: bool
    formatted: str = ""
    message: str = ""

@dataclass(frozen=True)
class RegexResult:
    valid: bool
    matches: bool | None = None
    message: str = ""

def format_json(source: str) -> DataFormatResult:
    """Validate and deterministically format a bounded JSON document."""
    if not isinstance(source, str) or len(source.encode("utf-8")) > MAX_DATA_BYTES:
        return DataFormatResult(True, False, message="JSON input must be text no larger than 64 KB.")
    try:
        value = json.loads(source)
    except (json.JSONDecodeError, RecursionError) as exc:
        return DataFormatResult(True, False, message=f"Invalid JSON: {exc}")
    return DataFormatResult(True, True, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))

def format_yaml(source: str) -> DataFormatResult:
    """Validate YAML with PyYAML's safe loader; PyYAML remains optional."""
    if not isinstance(source, str) or len(source.encode("utf-8")) > MAX_DATA_BYTES:
        return DataFormatResult(True, False, message="YAML input must be text no larger than 64 KB.")
    try:
        import yaml
    except ImportError:
        return DataFormatResult(False, False, message="YAML tools are unavailable. Install the optional PyYAML package.")
    try:
        if any(type(token).__name__ in {"AliasToken", "AnchorToken"} for token in yaml.scan(source)):
            return DataFormatResult(True, False, message="YAML anchors and aliases are disabled for safety.")
        value = yaml.safe_load(source)
        formatted = yaml.safe_dump(value, allow_unicode=True, sort_keys=True)
    except Exception as exc:
        return DataFormatResult(True, False, message=f"Invalid or unsupported YAML: {str(exc)[:240]}")
    return DataFormatResult(True, True, formatted)

def _has_risky_group_repetition(pattern: str) -> bool:
    """Reject quantified groups containing alternation or another quantifier."""
    stack: list[dict[str, bool]] = []
    escaped = False
    in_class = False
    for index, char in enumerate(pattern):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == "[" and not in_class:
            in_class = True
            continue
        if char == "]" and in_class:
            in_class = False
            continue
        if in_class:
            continue
        if char == "(":
            stack.append({"quantifier": False, "alternation": False})
        elif char in "*+?" and stack:
            stack[-1]["quantifier"] = True
        elif char == "|" and stack:
            stack[-1]["alternation"] = True
        elif char == ")" and stack:
            group = stack.pop()
            quantified = index + 1 < len(pattern) and pattern[index + 1] in "*+?{"
            risky = quantified and (group["quantifier"] or group["alternation"])
            if stack:
                stack[-1]["quantifier"] = stack[-1]["quantifier"] or group["quantifier"] or risky
                stack[-1]["alternation"] = stack[-1]["alternation"] or group["alternation"]
            if risky:
                return True
    return False

def _has_excessive_repetition(pattern: str) -> bool:
    """Keep the number of unbounded/optional repeats small to limit backtracking."""
    escaped = False
    in_class = False
    repeats = 0
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if escaped:
            escaped = False
            index += 1
            continue
        if char == "\\\\":
            escaped = True
            index += 1
            continue
        if char == "[" and not in_class:
            in_class = True
        elif char == "]" and in_class:
            in_class = False
        elif not in_class and char in "*+?":
            repeats += 1
        elif not in_class and char == "{":
            end = pattern.find("}", index + 1)
            if end != -1:
                quantifier = pattern[index + 1:end]
                if re.fullmatch(r"\\d*,\\d*", quantifier) and (quantifier.endswith(",") or quantifier.startswith(",")):
                    repeats += 1
                index = end
        index += 1
    return repeats > 3


def test_regex(pattern: str, sample: str = "") -> RegexResult:
    """Compile and test a conservative regex subset against a short sample."""
    if not isinstance(pattern, str) or len(pattern) > MAX_REGEX_LENGTH:
        return RegexResult(False, message="Pattern must be text no longer than 200 characters.")
    if not isinstance(sample, str) or len(sample) > MAX_REGEX_SAMPLE:
        return RegexResult(False, message="Sample text must be no longer than 256 characters.")
    if re.search(r"\\[1-9]", pattern) or any(token in pattern for token in ("(?=", "(?!", "(?<", "(?P=")):
        return RegexResult(False, message="This tester disables backreferences and lookaround assertions for safety.")
    if _has_risky_group_repetition(pattern) or _has_excessive_repetition(pattern):
        return RegexResult(False, message="Potentially unsafe nested or ambiguous repetition was rejected.")
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        return RegexResult(False, message=f"Invalid regular expression: {exc}")
    if not sample:
        return RegexResult(True, None, "Pattern compiled successfully. Supply sample text to test a match.")
    try:
        matched = compiled.search(sample) is not None
    except (RecursionError, re.error):
        return RegexResult(False, message="The expression could not be evaluated safely.")
    return RegexResult(True, matched, "Match found." if matched else "No match found.")
