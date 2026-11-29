"""Read-only, bounded inspection of uploaded Python project archives."""
from __future__ import annotations
import io
import stat
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

from bot.services.programming.code_review import review_python
from bot.services.programming.dependencies import analyze_dependencies

MAX_UPLOAD_BYTES = 1024 * 1024
MAX_ARCHIVE_FILES = 40
MAX_FILE_BYTES = 128 * 1024
MAX_TOTAL_UNCOMPRESSED = 2 * 1024 * 1024
_TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml"}

class ProjectInputError(ValueError):
    """Raised when an upload is not a safe supported project input."""

@dataclass(frozen=True)
class ProjectReport:
    file_count: int
    python_files: int
    dependencies: tuple[str, ...]
    documentation: str
    findings: tuple[str, ...]

def _safe_name(name: str) -> bool:
    if not name or "\\" in name:
        return False
    path = PurePosixPath(name)
    return not path.is_absolute() and all(part not in {"", ".", ".."} for part in path.parts)

def _read_archive(data: bytes) -> dict[str, str]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ProjectInputError("The ZIP archive is invalid.") from exc
    files: dict[str, str] = {}
    infos = archive.infolist()
    if len(infos) > MAX_ARCHIVE_FILES:
        archive.close()
        raise ProjectInputError("The project archive contains more than 40 entries.")
    total = 0
    try:
        for info in infos:
            if not _safe_name(info.filename):
                raise ProjectInputError("The archive contains an unsafe path.")
            if info.is_dir():
                continue
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ProjectInputError("Symbolic links are not accepted in project archives.")
            total += info.file_size
            if info.file_size > MAX_FILE_BYTES or total > MAX_TOTAL_UNCOMPRESSED:
                raise ProjectInputError("The uncompressed project exceeds the inspection size limits.")
            if PurePosixPath(info.filename).suffix.lower() not in _TEXT_SUFFIXES:
                continue
            with archive.open(info) as stream:
                raw = stream.read(MAX_FILE_BYTES + 1)
            if len(raw) > MAX_FILE_BYTES:
                raise ProjectInputError("An archive file exceeds the 128 KB inspection limit.")
            try:
                files[info.filename] = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
    except ProjectInputError:
        raise
    except (RuntimeError, zipfile.BadZipFile, OSError) as exc:
        raise ProjectInputError("The project archive could not be read safely.") from exc
    finally:
        archive.close()
    return files

def analyze_project_upload(filename: str, data: bytes) -> ProjectReport:
    """Inspect a ZIP or one supported text file without extracting it to disk."""
    if not isinstance(data, bytes) or len(data) > MAX_UPLOAD_BYTES:
        raise ProjectInputError("Upload must be bytes no larger than 1 MB.")
    if not isinstance(filename, str):
        raise ProjectInputError("A filename is required.")
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix == ".zip":
        files = _read_archive(data)
    elif suffix in _TEXT_SUFFIXES:
        try:
            files = {filename: data.decode("utf-8")}
        except UnicodeDecodeError as exc:
            raise ProjectInputError("Project source files must use UTF-8 encoding.") from exc
    else:
        raise ProjectInputError("Upload a .zip, .py, .md, .txt or .toml file.")
    if not files:
        raise ProjectInputError("No supported text files were found in the upload.")
    python_items = [(name, text) for name, text in files.items() if name.lower().endswith(".py")]
    dependency_names: set[str] = set()
    findings: list[str] = []
    docs: list[str] = []
    for name, source in python_items:
        report = review_python(source)
        if not report.valid:
            findings.append(f"{name}: {report.error}")
            continue
        if '"""' in source or "'''" in source:
            docs.append(f"{name}: docstring markers detected")
        for finding in report.findings[:8]:
            findings.append(f"{name}:{finding.line} [{finding.rule_id}] {finding.message}")
    for name, content in files.items():
        base = PurePosixPath(name).name.lower()
        if base == "requirements.txt":
            parsed = analyze_dependencies(base, content)
            dependency_names.update(parsed.dependencies)
        elif base == "pyproject.toml":
            parsed = analyze_dependencies(base, content)
            dependency_names.update(parsed.dependencies)
            if parsed.message:
                findings.append(f"{name}: {parsed.message}")
    readme = next((value for name, value in files.items() if PurePosixPath(name).name.lower().startswith("readme")), "")
    if readme:
        docs.append("README present")
    if not docs:
        docs.append("No module docstrings or README were detected.")
    return ProjectReport(
        file_count=len(files),
        python_files=len(python_items),
        dependencies=tuple(sorted(dependency_names)),
        documentation="\n".join(docs),
        findings=tuple(findings[:20]),
    )
