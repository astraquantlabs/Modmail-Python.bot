import json
import zipfile
from io import BytesIO

import pytest

from bot.services.programming.project import analyze_project_upload, ProjectInputError
from bot.services.programming.code_review import review_python
from bot.services.programming.data_tools import format_json, format_yaml, test_regex as validate_regex
from bot.services.programming.learning import get_quiz, grade_quiz


def make_zip(files):
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    return stream.getvalue()


def test_project_analyzer_reads_python_and_dependency_manifests():
    data = make_zip({
        "src/app.py": 'import os\n\ndef greet(name):\n    return "hello " + name\n',
        "requirements.txt": "aiohttp>=3.9\n# comment\npytest==8.0\n",
        "README.md": "# Example\n",
    })

    report = analyze_project_upload("project.zip", data)

    assert report.file_count == 3
    assert report.python_files == 1
    assert "aiohttp" in report.dependencies
    assert "pytest" in report.dependencies
    assert report.documentation


def test_project_analyzer_rejects_zip_path_traversal():
    data = make_zip({"../escape.py": "print('unsafe')\n"})

    with pytest.raises(ProjectInputError, match="unsafe path"):
        analyze_project_upload("project.zip", data)


def test_project_analyzer_rejects_non_project_uploads_and_oversized_input():
    with pytest.raises(ProjectInputError):
        analyze_project_upload("image.png", b"not a project")
    with pytest.raises(ProjectInputError, match="1 MB"):
        analyze_project_upload("project.zip", b"x" * (1024 * 1024 + 1))


def test_static_review_reports_parse_errors_and_dangerous_calls():
    report = review_python("import os\neval('1 + 1')\nos.system('echo hi')\n")

    assert report.valid is True
    assert {item.rule_id for item in report.findings} >= {"PY001", "PY002"}


def test_static_review_reports_mutable_defaults_and_handles_invalid_python():
    report = review_python("def add(value, items=[]):\n    return items + [value]\n")
    assert "PY003" in {item.rule_id for item in report.findings}

    invalid = review_python("def broken(:\n")
    assert invalid.valid is False
    assert invalid.error


def test_json_formatter_returns_normalized_json_and_clear_errors():
    result = format_json('{"b":2,"a":1}')

    assert result.valid
    assert result.formatted == json.dumps({"b": 2, "a": 1}, indent=2, ensure_ascii=False, sort_keys=True)
    assert not format_json("{").valid


def test_yaml_formatter_uses_safe_loader_and_handles_optional_dependency(monkeypatch):
    result = format_yaml("name: Programming Bot\nactive: true\n")
    if result.available:
        assert result.valid
        assert "Programming Bot" in result.formatted

    unsafe = format_yaml("!!python/object/apply:os.system ['echo unsafe']")
    assert not unsafe.valid or not unsafe.available


def test_regex_tester_compiles_matches_and_rejects_risky_patterns():
    valid = validate_regex(r"^hello\s+world$", "hello world")
    assert valid.valid and valid.matches is True

    invalid = validate_regex("[", "text")
    assert not invalid.valid

    risky = validate_regex(r"(a+)+$", "a" * 100)
    assert not risky.valid
    assert "unsafe" in risky.message.lower()


def test_quiz_catalog_and_answer_grading_are_deterministic():
    quiz = get_quiz("python-basics")
    assert quiz is not None
    assert quiz.questions
    assert grade_quiz("python-basics", 0, quiz.questions[0].answer) is True
    assert grade_quiz("python-basics", 0, "not-the-answer") is False
    assert grade_quiz("missing", 0, "x") is None

from bot.services.programming.documentation import generate_python_docs
from bot.services.programming.dependencies import analyze_dependencies


def test_documentation_generator_extracts_functions_and_class_docstrings():
    result = generate_python_docs('"""Module summary."""\ndef greet(name: str) -> str:\n    """Greet a person."""\n    return name\n')

    assert "Module summary." in result
    assert "greet" in result
    assert "Greet a person." in result


def test_dependency_analyzer_supports_pyproject_and_rejects_unknown_manifests():
    result = analyze_dependencies("pyproject.toml", '[project]\ndependencies = ["aiohttp>=3.9", "discord.py>=2.4"]\n')

    assert result.dependencies == ("aiohttp", "discord.py")
    assert analyze_dependencies("setup.cfg", "").message


def test_regex_tester_rejects_more_backreferences_and_ambiguous_repeats():
    assert not validate_regex(r"(a)\3", "aaa").valid
    assert not validate_regex("a*a*a*b", "a" * 200).valid
    assert not validate_regex(r"(a|aa)+$", "a" * 200).valid


def test_static_review_flags_maintainability_hotspots():
    long_function = "def large():\n" + "    pass\n" * 55
    report = review_python(long_function)
    assert "PY007" in {item.rule_id for item in report.findings}

    many_parameters = "def too_many(a, b, c, d, e, f, g, h):\n    return a\n"
    report = review_python(many_parameters)
    assert "PY008" in {item.rule_id for item in report.findings}


from bot.services.programming.toolkit import validate_python


def test_python_validation_rejects_compilation_scope_errors_without_execution():
    invalid = validate_python("return 42")
    assert invalid.valid is False
    assert "return" in invalid.message.lower()

    valid = validate_python("def answer():\n    return 42\n")
    assert valid.valid is True

    # Compilation must not execute the submitted module body.
    executable_if_run = validate_python("raise RuntimeError('must not run')")
    assert executable_if_run.valid is True


def test_static_review_rejects_compilation_scope_errors():
    invalid = review_python("return 42")
    assert invalid.valid is False
    assert "return" in invalid.error.lower()

    valid = review_python("def answer():\n    return 42\n")
    assert valid.valid is True


@pytest.mark.parametrize("source", [
    "NaN",
    "Infinity",
    "-Infinity",
    '{"value": 1e400}',
])
def test_json_formatter_rejects_non_finite_and_overflowing_numbers(source):
    result = format_json(source)
    assert result.valid is False
    assert result.message


def test_json_formatter_escapes_unpaired_surrogates_and_preserves_unicode():
    source = r'{"emoji":"\ud83d\ude00","broken":"\ud800","word":"café"}'
    result = format_json(source)

    assert result.valid is True
    assert "😀" in result.formatted
    assert r"\ud800" in result.formatted
    assert "café" in result.formatted
    result.formatted.encode("utf-8")
    decoded = json.loads(result.formatted)
    assert decoded["broken"] == chr(0xD800)
    assert decoded["emoji"] == "😀"


def test_json_formatter_handles_literal_unpaired_surrogate_input():
    result = format_json(chr(0xD800))
    assert result.valid is False
    assert "UTF-8" in result.message


def test_static_review_rejects_non_utf8_source_without_raising():
    result = review_python(chr(0xD800))

    assert result.valid is False
    assert "UTF-8" in result.error


def test_static_review_handles_ast_recursion_failure(monkeypatch):
    import bot.services.programming.code_review as code_review

    def raise_recursion_error(_source):
        raise RecursionError("synthetic parser depth failure")

    monkeypatch.setattr(code_review.ast, "parse", raise_recursion_error)
    result = code_review.review_python("value = 1")

    assert result.valid is False
    assert "nested too deeply" in result.error



def test_dependency_analyzer_rejects_non_utf8_manifest_without_raising():
    result = analyze_dependencies("requirements.txt", chr(0xD800))

    assert result.dependencies == ()
    assert "UTF-8" in result.message


def test_documentation_generator_rejects_non_utf8_source_without_raising():
    with pytest.raises(ValueError, match="UTF-8"):
        generate_python_docs(chr(0xD800))


def test_documentation_generator_handles_ast_recursion_failure(monkeypatch):
    import bot.services.programming.documentation as documentation

    def raise_recursion_error(_source):
        raise RecursionError("synthetic parser depth failure")

    monkeypatch.setattr(documentation.ast, "parse", raise_recursion_error)

    with pytest.raises(ValueError, match="nested too deeply"):
        documentation.generate_python_docs("value = 1")
