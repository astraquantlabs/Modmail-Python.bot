from types import SimpleNamespace
import importlib.util
import sys

from bot.services.programming.formatting import format_python
from bot.services.programming.explanations import explain_python_error
from bot.services.programming.snippets import get_snippet, list_snippets
from bot.services.programming.toolkit import validate_python


def test_validate_python_accepts_valid_source_without_executing_it():
    result = validate_python("value = 2 + 3\nprint(value)\n")

    assert result.valid is True
    assert result.line is None
    assert result.message is None


def test_validate_python_reports_the_line_of_a_syntax_error():
    result = validate_python("value = 1\ndef broken(:\n    pass\n")

    assert result.valid is False
    assert result.line == 2
    assert "SyntaxError" in result.message


def test_validate_python_accepts_empty_source():
    assert validate_python("").valid is True


def test_format_python_reports_when_optional_black_is_unavailable(monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None if name == "black" else None)
    source = "value=1"

    result = format_python(source)

    assert result.formatted is False
    assert result.source == source
    assert "Black" in result.message


def test_format_python_uses_black_when_available(monkeypatch):
    fake_black = SimpleNamespace(
        Mode=lambda: object(),
        format_str=lambda source, mode: "value = 1\n",
    )
    monkeypatch.setitem(sys.modules, "black", fake_black)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object() if name == "black" else None)

    result = format_python("value=1")

    assert result.formatted is True
    assert result.source == "value = 1\n"
    assert result.message is None


def test_format_python_returns_a_failure_when_black_rejects_the_source(monkeypatch):
    def reject_source(source, mode):
        raise ValueError("cannot format")

    fake_black = SimpleNamespace(Mode=lambda: object(), format_str=reject_source)
    monkeypatch.setitem(sys.modules, "black", fake_black)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object() if name == "black" else None)

    result = format_python("not valid python :")

    assert result.formatted is False
    assert result.source == "not valid python :"
    assert "cannot format" in result.message


def test_explain_python_error_recognizes_common_name_error():
    result = explain_python_error("NameError: name 'total' is not defined")

    assert result.category == "name-error"
    assert "defined" in result.explanation.lower()


def test_explain_python_error_has_a_neutral_fallback_for_unknown_errors():
    result = explain_python_error("UnusualRuntimeFault: opaque failure")

    assert result.category == "unknown"
    assert result.title
    assert "traceback" in result.explanation.lower()


def test_get_snippet_is_case_insensitive_and_returns_reviewed_python_code():
    snippet = get_snippet("HELLO-PYTHON")

    assert snippet is not None
    assert snippet.language == "python"
    assert "print(" in snippet.code


def test_get_snippet_returns_none_for_unknown_names():
    assert get_snippet("this-snippet-does-not-exist") is None


def test_list_snippets_is_deterministic_and_contains_unique_names():
    snippets = list_snippets()
    names = [snippet.name for snippet in snippets]

    assert names == sorted(names)
    assert len(names) == len(set(names))
    assert "hello-python" in names
