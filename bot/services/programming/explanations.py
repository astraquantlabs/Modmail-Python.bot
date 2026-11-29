"""Curated, deterministic explanations for common Python errors."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ExplanationResult:
    category: str
    title: str
    explanation: str


_RULES = (
    ("name-error", re.compile(r"\bNameError\b", re.IGNORECASE), "NameError", "Python tried to use a variable or name that has not been defined in the current scope. Check spelling, assignment order and scope."),
    ("type-error", re.compile(r"\bTypeError\b", re.IGNORECASE), "TypeError", "An operation or function received a value of an incompatible type. Check the values passed to the operation and convert them when appropriate."),
    ("syntax-error", re.compile(r"\bSyntaxError\b", re.IGNORECASE), "SyntaxError", "Python could not parse the source. Check the reported line for missing punctuation, unmatched brackets or invalid syntax."),
    ("indentation-error", re.compile(r"\bIndentationError\b|\bTabError\b", re.IGNORECASE), "IndentationError", "The indentation is inconsistent or invalid. Use consistent spaces and align each block with its parent statement."),
    ("module-not-found", re.compile(r"\bModuleNotFoundError\b|\bImportError\b", re.IGNORECASE), "Import error", "Python could not import the requested module or name. Check the module spelling and whether the dependency is installed in the active environment."),
    ("attribute-error", re.compile(r"\bAttributeError\b", re.IGNORECASE), "AttributeError", "The object does not provide the requested attribute. Check the object's type and the attribute name."),
    ("index-error", re.compile(r"\bIndexError\b", re.IGNORECASE), "IndexError", "A sequence was accessed at a position outside its available range. Check its length and the index calculation."),
    ("key-error", re.compile(r"\bKeyError\b", re.IGNORECASE), "KeyError", "A dictionary lookup requested a key that is not present. Check available keys or use a safe lookup when absence is expected."),
    ("zero-division", re.compile(r"\bZeroDivisionError\b", re.IGNORECASE), "ZeroDivisionError", "A division or modulo operation used zero as its divisor. Validate the divisor before performing the operation."),
    ("file-not-found", re.compile(r"\bFileNotFoundError\b", re.IGNORECASE), "FileNotFoundError", "The requested file path could not be found. Check the path, working directory and whether the file exists."),
)


def explain_python_error(message: str) -> ExplanationResult:
    """Explain common exception names without evaluating traceback content."""
    text = str(message)
    for category, pattern, title, explanation in _RULES:
        if pattern.search(text):
            return ExplanationResult(category=category, title=title, explanation=explanation)
    return ExplanationResult(
        category="unknown",
        title="Unrecognized Python error",
        explanation=(
            "This error is not in the built-in explanation guide. Read the final line of the traceback first, "
            "then inspect the file and line reported above it. Share the complete traceback and a minimal "
            "reproducible example when asking for help."
        ),
    )
