import io
import zipfile
import pytest
from bot.services.programming.advanced import (
    analyze_dependencies, analyze_project_archive, check_quiz_answer,
    format_json, format_yaml, generate_python_docs, get_quiz,
    review_python_source, validate_regex,
)
from bot.services.programming.github import validate_repository

def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()

def test_static_review_flags_dynamic_execution_and_shell_true():
    findings = review_python_source("import subprocess\neval(user_input)\nsubprocess.run(command, shell=True)\n")
    assert any("eval()" in item for item in findings)
    assert any("shell=True" in item for item in findings)

def test_static_review_reports_syntax_errors_without_running_source():
    findings = review_python_source("raise RuntimeError('must never execute')\ndef broken(:")
    assert len(findings) == 1 and "syntax error" in findings[0]

def test_docs_generator_extracts_module_and_function_docstrings():
    result = generate_python_docs('"""Example module."""\ndef greet(name):\n    """Return a greeting."""\n    return name\n', "sample")
    assert "# sample" in result and "Example module." in result
    assert "greet(name)" in result and "Return a greeting." in result

def test_requirements_analyzer_ignores_comments_and_pip_options():
    result = analyze_dependencies("requirements.txt", "discord.py>=2.4\n# comment\n-r base.txt\nrequests[socks]>=2\n")
    assert result.dependencies == ("discord.py", "requests") and result.warnings

def test_pyproject_dependency_analyzer_reads_pep621_dependencies():
    result = analyze_dependencies("pyproject.toml", '[project]\ndependencies = ["aiohttp>=3.9", "discord.py>=2.4"]\n')
    assert result.dependencies == ("aiohttp", "discord.py")

def test_json_formatter_formats_valid_json_and_rejects_invalid_json():
    assert format_json('{"x":1}') == '{\n  "x": 1\n}\n'
    with pytest.raises(ValueError, match="Invalid JSON"):
        format_json("{x:1}")

def test_yaml_formatter_uses_safe_loader():
    pytest.importorskip("yaml")
    assert "name: bot" in format_yaml("name: bot\n")

def test_regex_validation_compiles_without_matching():
    assert validate_regex(r"^[a-z]+$")[0] is True
    valid, message = validate_regex("(")
    assert not valid and "Invalid regular expression" in message

def test_quiz_answers_are_checked_and_explained():
    assert get_quiz(1) is not None
    assert check_quiz_answer(1, "b")[0] is True
    assert check_quiz_answer(1, "a")[0] is False
    assert check_quiz_answer(99, "a")[0] is False

def test_project_zip_analysis_never_extracts_and_generates_readme():
    report = analyze_project_archive(make_zip({
        "sample/main.py": '"""Example."""\ndef run():\n    return 1\n',
        "sample/requirements.txt": "requests>=2\n",
        "sample/ignored.txt": "ignored",
    }), "sample")
    assert report.file_count == 3 and report.python_files == 1
    assert report.dependencies == ("requests",) and "sample/main.py" in report.readme
    assert any("no docstring" in finding.lower() for finding in report.findings)

def test_project_zip_rejects_path_traversal():
    with pytest.raises(ValueError, match="unsafe file path"):
        analyze_project_archive(make_zip({"../outside.py": "pass"}))

def test_project_zip_rejects_invalid_archives_and_oversized_payloads():
    with pytest.raises(ValueError, match="valid ZIP"):
        analyze_project_archive(b"not a zip")
    with pytest.raises(ValueError, match="2 MB"):
        analyze_project_archive(b"x" * (2 * 1024 * 1024 + 1))

def test_github_repository_validation_blocks_path_injection():
    assert validate_repository("octocat", "hello-world") == ("octocat", "hello-world")
    with pytest.raises(ValueError):
        validate_repository("../octocat", "repo")

def test_advanced_commands_are_registered():
    from bot.cogs.advanced_programming import AdvancedProgramming
    names = {command.name for command in AdvancedProgramming(None).get_commands()}
    assert {"projectanalyze", "codereview", "gendocs", "deps", "jsonfmt", "yamlfmt",
            "regexcheck", "pyquiz", "pyquizanswer", "ghrepo", "ghissue", "ghpr"} <= names
