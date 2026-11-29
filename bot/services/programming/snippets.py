"""Small, reviewed source snippets for common programming tasks."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Snippet:
    name: str
    language: str
    description: str
    code: str


_SNIPPETS = {
    "hello-python": Snippet(
        name="hello-python",
        language="python",
        description="Print a short greeting.",
        code='print("Hello, world!")',
    ),
    "read-input-python": Snippet(
        name="read-input-python",
        language="python",
        description="Read one line from standard input and display it.",
        code='value = input()\nprint(value)',
    ),
    "function-python": Snippet(
        name="function-python",
        language="python",
        description="Define and call a function with one argument.",
        code="def greet(name: str) -> str:\n    return f\"Hello, {name}!\"\n\nprint(greet(\"Python\"))",
    ),
}


def get_snippet(name: str) -> Snippet | None:
    """Return a named snippet, ignoring surrounding whitespace and case."""
    return _SNIPPETS.get(name.strip().lower())


def list_snippets() -> tuple[Snippet, ...]:
    """Return snippets in stable alphabetical order."""
    return tuple(_SNIPPETS[name] for name in sorted(_SNIPPETS))
