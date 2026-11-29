"""Generate a README-oriented API outline from Python syntax trees."""
from __future__ import annotations
import ast

MAX_SOURCE_BYTES = 32 * 1024

def generate_python_docs(source: str, filename: str = "module.py") -> str:
    """Draft documentation from declarations and docstrings without importing code."""
    if not isinstance(source, str):
        raise ValueError("Source must be text no larger than 32 KB.")
    try:
        source_size = len(source.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise ValueError("Source must contain valid UTF-8 text.") from exc
    if source_size > MAX_SOURCE_BYTES:
        raise ValueError("Source must be text no larger than 32 KB.")
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(f"Cannot generate documentation: syntax error on line {exc.lineno}: {exc.msg}") from exc
    except RecursionError as exc:
        raise ValueError("Source is nested too deeply to generate documentation safely.") from exc
    lines = [f"# {filename}", "", "## Overview", "", ast.get_docstring(tree) or "No module docstring was found.", "", "## API", ""]
    count = 0
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
            signature = f"{prefix}def {node.name}({ast.unparse(node.args)})"
            if node.returns is not None:
                signature += f" -> {ast.unparse(node.returns)}"
            lines.extend([f"### {node.name}", "", signature, "", ast.get_docstring(node) or "No docstring provided.", ""])
            count += 1
        elif isinstance(node, ast.ClassDef):
            bases = f"({', '.join(ast.unparse(base) for base in node.bases)})" if node.bases else ""
            lines.extend([f"### Class {node.name}{bases}", "", ast.get_docstring(node) or "No class docstring provided.", ""])
            count += 1
            for member in node.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    prefix = "async " if isinstance(member, ast.AsyncFunctionDef) else ""
                    signature = f"{prefix}def {member.name}({ast.unparse(member.args)})"
                    if member.returns is not None:
                        signature += f" -> {ast.unparse(member.returns)}"
                    lines.extend([f"#### {member.name}", "", signature, "", ast.get_docstring(member) or "No docstring provided.", ""])
                    count += 1
    if not count:
        lines.append("No public functions or classes were detected.")
    lines.extend(["## Generation note", "", "This is a static documentation draft. Review it before publishing; source code was parsed, not executed.", ""])
    return "\n".join(lines)[:18000]
