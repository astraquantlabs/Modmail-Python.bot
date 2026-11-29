import pytest

from bot.services.code_analysis import analyze_source, format_json


def test_python_analysis_uses_parser_and_accepts_valid_source():
    result = analyze_source("py", "def add(a, b):\n    return a + b\n")

    assert result.status == "valid"
    assert result.language == "python"
    assert result.engine == "ast"


def test_python_analysis_reports_syntax_error_location():
    result = analyze_source("python", "def broken(:\n    pass\n")

    assert result.status == "invalid"
    assert result.line == 1
    assert result.column is not None


def test_json_analysis_accepts_valid_json():
    result = analyze_source("json", '{"enabled": true, "count": 3}')

    assert result.status == "valid"
    assert result.engine == "json"


def test_json_analysis_rejects_invalid_json_with_location():
    result = analyze_source("json", '{"enabled": true,,}')

    assert result.status == "invalid"
    assert result.line == 1
    assert result.column is not None


def test_unsupported_language_is_not_misreported_as_valid():
    result = analyze_source("rust", "fn main() {}")

    assert result.status == "unsupported"
    assert "not available" in result.message.lower()


def test_source_size_is_bounded():
    with pytest.raises(ValueError, match="maximum"):
        analyze_source("python", "x = 1\n" * 2000)


def test_json_formatter_preserves_unicode_and_sorts_nothing():
    formatted = format_json('{"z": 1, "name": "café"}')

    assert formatted == '{\n  "z": 1,\n  "name": "café"\n}'

def test_json_analysis_rejects_nonstandard_nan_constant():
    result = analyze_source("json", '{"value": NaN}')

    assert result.status == "invalid"
    assert "non-standard" in result.message.lower()


def test_json_analysis_handles_excessive_nesting_without_raising():
    result = analyze_source("json", "[" * 1500 + "0" + "]" * 1500)

    assert result.status == "invalid"
    assert result.message


def test_python_analysis_handles_excessive_nesting_without_raising():
    result = analyze_source("python", "(" * 1500 + "0" + ")" * 1500)

    assert result.status == "invalid"
    assert result.message

def test_json_depth_scanner_ignores_delimiters_inside_strings():
    result = analyze_source("json", '{"text": "[{}] and \\"quoted\\""}')

    assert result.status == "valid"

def test_python_outline_lists_only_top_level_definitions_and_imports():
    from bot.services.code_analysis import python_outline

    result = python_outline(
        "import os\\nfrom pathlib import Path\\n\\n"
        "class Worker:\\n    def run(self):\\n        pass\\n\\n"
        "def build():\\n    return Worker()\\n"
    )

    assert result["imports"] == ["os", "pathlib.Path"]
    assert result["classes"] == ["Worker"]
    assert result["functions"] == ["build"]


def test_python_outline_rejects_invalid_syntax():
    from bot.services.code_analysis import python_outline

    with pytest.raises(SyntaxError):
        python_outline("def broken(:")
