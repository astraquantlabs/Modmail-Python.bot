"""Bounded, non-executing programming project analysis utilities."""
from __future__ import annotations
import ast, io, json, re, stat, zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
MAX_PROJECT_FILES = 100
MAX_FILE_BYTES = 256 * 1024
MAX_PROJECT_UNCOMPRESSED = 5 * 1024 * 1024
MAX_SOURCE_CHARS = 20_000

@dataclass(frozen=True)
class ProjectReport:
    file_count: int
    python_files: int
    dependencies: tuple[str, ...]
    findings: tuple[str, ...]
    readme: str

@dataclass(frozen=True)
class DependencyReport:
    dependencies: tuple[str, ...]
    warnings: tuple[str, ...]

@dataclass(frozen=True)
class QuizQuestion:
    question_id: int
    question: str
    choices: tuple[str, ...]
    answer: str
    explanation: str

def review_python_source(source: str, filename: str = "main.py") -> tuple[str, ...]:
    """Return conservative AST findings; source is parsed, never executed."""
    if not isinstance(source, str) or len(source.encode("utf-8")) > MAX_FILE_BYTES:
        raise ValueError("Python source must be text no larger than 256 KB.")
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as exc:
        return (f"{filename}:{exc.lineno or 1}: syntax error: {exc.msg}",)
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else None
            dotted = (f"{node.func.value.id}.{node.func.attr}" if isinstance(node.func, ast.Attribute)
                      and isinstance(node.func.value, ast.Name) else None)
            if name in {"eval", "exec"}:
                findings.append(f"{filename}:{node.lineno}: dynamic {name}() execution; review untrusted-input exposure.")
            if dotted == "os.system":
                findings.append(f"{filename}:{node.lineno}: os.system() invokes a shell; prefer argument-list subprocess APIs.")
            if dotted in {"pickle.loads", "pickle.load"}:
                findings.append(f"{filename}:{node.lineno}: pickle deserialization is unsafe for untrusted data.")
            if dotted in {"subprocess.run", "subprocess.call", "subprocess.Popen"}:
                if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in node.keywords):
                    findings.append(f"{filename}:{node.lineno}: subprocess uses shell=True; review command injection risk.")
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(f"{filename}:{node.lineno}: bare except catches every exception; catch specific exceptions.")
        if isinstance(node, ast.ExceptHandler) and isinstance(node.type, ast.Name) and node.type.id == "BaseException":
            findings.append(f"{filename}:{node.lineno}: catching BaseException can hide shutdown and cancellation signals.")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and ast.get_docstring(node) is None:
            findings.append(f"{filename}:{node.lineno}: {node.__class__.__name__} '{node.name}' has no docstring.")
    return tuple(dict.fromkeys(findings))

def generate_python_docs(source: str, module_name: str = "module") -> str:
    """Generate a Markdown API outline from top-level Python declarations."""
    if not isinstance(source, str) or len(source.encode("utf-8")) > MAX_FILE_BYTES:
        raise ValueError("Python source must be text no larger than 256 KB.")
    tree = ast.parse(source)
    lines = [f"# {module_name}", "", ast.get_docstring(tree) or "No module docstring is defined.", "", "## API", ""]
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    if not nodes:
        lines.append("No top-level classes or functions were found.")
    for node in nodes:
        kind = "Class" if isinstance(node, ast.ClassDef) else "Function"
        args = f"({', '.join(a.arg for a in node.args.args)})" if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else ""
        lines.extend([f"### {kind}: {node.name}{args}", "", ast.get_docstring(node) or "No docstring provided.", ""])
    return "\n".join(lines).strip() + "\n"

def analyze_dependencies(filename: str, content: str) -> DependencyReport:
    """Read requirements.txt or pyproject.toml without installing dependencies."""
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_FILE_BYTES:
        raise ValueError("Dependency file must be text no larger than 256 KB.")
    if filename.lower().endswith(("requirements.txt", "requirements-dev.txt")):
        found, warnings = [], []
        for number, raw in enumerate(content.splitlines(), 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if line.startswith(("-", "git+", "http:", "https:")):
                warnings.append(f"Line {number}: external or pip-option requirement was not resolved.")
                continue
            match = re.match(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)(?:\[[^\]]+\])?(?:\s*.*)?$", line)
            if match:
                found.append(match.group(1))
            else:
                warnings.append(f"Line {number}: could not parse requirement.")
        return DependencyReport(tuple(dict.fromkeys(found)), tuple(warnings))
    if not filename.lower().endswith("pyproject.toml"):
        raise ValueError("Upload requirements.txt or pyproject.toml.")
    try:
        try:
            import tomllib
        except ImportError:
            import tomli as tomllib
        doc = tomllib.loads(content)
    except ImportError as exc:
        raise ValueError("TOML parsing on Python 3.10 requires the optional tomli package.") from exc
    except Exception as exc:
        raise ValueError(f"Invalid pyproject.toml: {exc}") from exc
    found = []
    project = doc.get("project", {})
    for item in project.get("dependencies", []):
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9_.-]*)", str(item))
        if match:
            found.append(match.group(1))
    for group in project.get("optional-dependencies", {}).values():
        for item in group:
            match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9_.-]*)", str(item))
            if match:
                found.append(match.group(1))
    poetry = doc.get("tool", {}).get("poetry", {}).get("dependencies", {})
    found.extend(str(name) for name in poetry if str(name).lower() != "python")
    return DependencyReport(tuple(dict.fromkeys(found)), ())

def format_json(source: str) -> str:
    """Validate and pretty-print JSON."""
    if len(source.encode("utf-8")) > MAX_SOURCE_CHARS:
        raise ValueError("JSON input exceeds the 20 KB limit.")
    try:
        value = json.loads(source)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"

def format_yaml(source: str) -> str:
    """Validate YAML with safe_load and return normalized safe YAML."""
    if len(source.encode("utf-8")) > MAX_SOURCE_CHARS:
        raise ValueError("YAML input exceeds the 20 KB limit.")
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("YAML support is optional; install PyYAML to enable it.") from exc
    try:
        return yaml.safe_dump(yaml.safe_load(source), sort_keys=False, allow_unicode=True)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {str(exc)[:300]}") from exc

def validate_regex(pattern: str) -> tuple[bool, str]:
    """Compile a regex only; never run it against untrusted input."""
    if not isinstance(pattern, str) or len(pattern) > 500:
        return False, "Pattern must be text no longer than 500 characters."
    try:
        re.compile(pattern)
    except re.error as exc:
        return False, f"Invalid regular expression: {exc}"
    return True, "Pattern compiles successfully. Matching is not run to avoid regex denial-of-service."

_QUIZ = (
    QuizQuestion(1, "Which Python type stores an ordered, mutable sequence?", ("tuple", "list", "str", "frozenset"), "b", "A list is ordered and mutable."),
    QuizQuestion(2, "What does len({'a': 1, 'b': 2}) return?", ("1", "2", "3", "Error"), "b", "A dictionary contains two key-value pairs."),
    QuizQuestion(3, "Which keyword defines an asynchronous function?", ("await", "async", "yield", "defer"), "b", "The async def syntax defines a coroutine function."),
    QuizQuestion(4, "Which JSON value represents no value?", ("None", "null", "nil", "undefined"), "b", "JSON uses null; Python uses None."),
)

def get_quiz(question_id: int = 1) -> QuizQuestion | None:
    """Return a fixed quiz question by its stable ID."""
    return next((q for q in _QUIZ if q.question_id == question_id), None)

def check_quiz_answer(question_id: int, answer: str) -> tuple[bool, str]:
    """Check an answer using a, b, c or d."""
    question = get_quiz(question_id)
    if question is None:
        return False, "Unknown question. Use !pyquiz to see available question IDs."
    answer = answer.strip().lower()
    if answer not in {"a", "b", "c", "d"}:
        return False, "Answer with a, b, c or d."
    if answer == question.answer:
        return True, f"Correct. {question.explanation}"
    return False, f"Not quite. Correct answer: {question.answer.upper()}. {question.explanation}"

def generate_readme(project_name: str, files: dict[str, str]) -> str:
    """Draft a README from a bounded mapping of source and metadata files."""
    name = re.sub(r"[\r\n]", "", str(project_name)).strip()[:80] or "Python Project"
    python_names = sorted(n for n in files if n.endswith(".py"))[:30]
    requirements = next((v for n, v in files.items() if n.endswith(("requirements.txt", "requirements-dev.txt"))), "")
    dependencies = analyze_dependencies("requirements.txt", requirements).dependencies if requirements else ()
    lines = [f"# {name}", "", "## Overview", "", "A Python project. Replace this paragraph with the project's purpose and usage.", "", "## Python modules", ""]
    lines.extend(f"- {item}" for item in python_names)
    if not python_names:
        lines.append("- No Python source files were found.")
    lines.extend(["", "## Dependencies", ""])
    lines.extend(f"- {item}" for item in dependencies)
    if not dependencies:
        lines.append("- No requirements were detected.")
    lines.extend(["", "## Development", "", "Run the project's tests with its configured test command.", ""])
    return "\n".join(lines)

def analyze_project_archive(archive: bytes, project_name: str = "Project") -> ProjectReport:
    """Inspect a ZIP without extracting files; enforce archive and member limits."""
    if not isinstance(archive, bytes) or len(archive) > MAX_ARCHIVE_BYTES:
        raise ValueError("Project ZIP must be no larger than 2 MB.")
    try:
        zipped = zipfile.ZipFile(io.BytesIO(archive))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("The attachment is not a valid ZIP archive.") from exc
    with zipped:
        infos = [i for i in zipped.infolist() if not i.is_dir()]
        if len(infos) > MAX_PROJECT_FILES:
            raise ValueError("Project ZIP contains more than 100 files.")
        if sum(i.file_size for i in infos) > MAX_PROJECT_UNCOMPRESSED:
            raise ValueError("Project ZIP expands beyond the 5 MB analysis limit.")
        files, findings, python_count = {}, [], 0
        for info in infos:
            name, path = info.filename, PurePosixPath(info.filename)
            mode = info.external_attr >> 16
            if not name or name.startswith("/") or "\\" in name or ".." in path.parts or path.is_absolute() or stat.S_ISLNK(mode):
                raise ValueError("Project ZIP contains an unsafe file path or symbolic link.")
            if info.file_size > MAX_FILE_BYTES:
                findings.append(f"{name[:100]}: skipped because it exceeds 256 KB.")
                continue
            if not name.lower().endswith((".py", "requirements.txt", "requirements-dev.txt", "pyproject.toml")):
                continue
            try:
                text = zipped.read(info).decode("utf-8")
            except (UnicodeDecodeError, RuntimeError, zipfile.BadZipFile):
                findings.append(f"{name[:100]}: skipped because it is not readable UTF-8 text.")
                continue
            files[name] = text
            if name.endswith(".py"):
                python_count += 1
                findings.extend(review_python_source(text, name))
        requirements = next((v for n, v in files.items() if n.endswith(("requirements.txt", "requirements-dev.txt"))), "")
        dependencies = analyze_dependencies("requirements.txt", requirements).dependencies if requirements else ()
        return ProjectReport(len(infos), python_count, tuple(dependencies), tuple(findings[:40]), generate_readme(project_name, files))
