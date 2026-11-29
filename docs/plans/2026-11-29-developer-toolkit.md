# Developer Toolkit Implementation Plan

> **For agentic workers:** Use the host's available task-by-task implementation workflow. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expand the bot's non-execution programming utilities while preserving every existing Python utility command.

**Architecture:** Keep deterministic programming logic in `bot/services/programming/` and expose it through the existing automatically loaded cog system. The toolkit must have no dependency on the execution runner and must continue working when no runner endpoint is configured.

**Tech Stack:** Python 3.10–3.14, discord.py hybrid commands, Python standard library, optional Black formatter, pytest, Pyflakes.

## Global Constraints

- Preserve existing installations and existing commands in `bot/cogs/python_tools.py`.
- Developer Toolkit must work when code execution is disabled or unavailable.
- Do not execute submitted code in the bot process.
- Avoid unnecessary mandatory dependencies.
- Keep deterministic logic in `bot/services/` and test it without a Discord connection.
- CI commands are `python -m compileall -q bot main.py`, `python -m pyflakes bot main.py`, and `python -m pytest -q`.
- Supported Python versions are 3.10, 3.11, 3.12, 3.13 and 3.14.

---

### Task 1: Deterministic programming utility services

**Files:**
- Create: `bot/services/programming/__init__.py`
- Create: `bot/services/programming/toolkit.py`
- Create: `bot/services/programming/formatting.py`
- Create: `bot/services/programming/explanations.py`
- Create: `bot/services/programming/snippets.py`
- Create: `tests/test_programming_toolkit.py`

**Interfaces:**
- Produces `validate_python(source: str) -> SyntaxResult`, returning validity plus syntax-error line, offset and message without executing source.
- Produces `format_python(source: str) -> FormatResult`; use Black only when installed, return a clear unavailable result when the optional formatter is absent, and never silently return unchanged text as a successful format.
- Produces `explain_python_error(message: str) -> ExplanationResult` using deterministic, curated traceback/error-pattern explanations; unknown errors return a neutral fallback.
- Produces `get_snippet(name: str) -> Snippet | None` and `list_snippets() -> tuple[Snippet, ...]`; snippet content is static, reviewed source text and is never executed.
- All result types are immutable dataclasses or similarly explicit typed values.

- [x] **Step 1: Add focused failing tests**

Test valid and invalid Python source; syntax errors at first and later lines; empty source; malformed Unicode; formatter installed and unavailable paths; formatter exceptions; known and unknown error explanations; case-insensitive snippet lookup; unknown snippet; deterministic snippet listing.

- [x] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/test_programming_toolkit.py`  
Expected: collection/import failures for the not-yet-created service modules.

- [x] **Step 3: Implement the minimum behavior**

Use `ast.parse` for syntax validation only. Do not compile or execute the submitted source. Resolve Black lazily so it remains optional. Keep explanations as data-driven pattern matches with bounded output. Store snippets in a small immutable mapping with language and description metadata. Reject neither unfamiliar valid Python nor unknown exceptions; report unknown cases as unclassified.

- [x] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/test_programming_toolkit.py`  
Expected: all toolkit service tests pass without network access or execution of user code.

- [x] **Step 5: Run affected integration checks**

Run: `python -m compileall -q bot/services/programming` and `python -m pyflakes bot/services/programming`  
Expected: no compile or lint errors.

- [x] **Step 6: Commit the passing deliverable**

```bash
git add bot/services/programming tests/test_programming_toolkit.py
git commit -m "feat: add deterministic programming toolkit services"
```

### Task 2: Discord commands and feature documentation

**Files:**
- Create: `bot/cogs/programming_tools.py`
- Modify: `README.md`
- Modify: `docs/FEATURES.md`
- Modify: `docs/SETUP.md`
- Test: `tests/test_programming_toolkit.py`
- Test: `tests/test_python_tools.py` (new command compatibility tests)

**Interfaces:**
- Cog consumes the Task 1 service functions and the existing `bot.session` for existing network lookups if those commands are moved.
- Produces hybrid commands `codecheck`, `formatcode`, `explainerror`, `snippet` and `snippets`.
- Existing commands `pypi`, `pep`, `docs`, `stackoverflow`, `charinfo`, `snowflake` and `zen` retain their names, aliases, argument behavior and response purpose.

- [x] **Step 1: Add focused failing tests**

Test that the new cog registers the documented commands; valid/invalid syntax responses are distinct; formatter-unavailable response is actionable; error explanation handles known and unknown input; snippet command returns only a known snippet; snippets list is bounded to Discord embed limits. Add regression tests that the existing Python utility command names and aliases remain registered.

- [x] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/test_python_tools.py tests/test_programming_toolkit.py`  
Expected: failures because the new cog and command wrappers are not yet present.

- [x] **Step 3: Implement the minimum behavior**

Use the repository's `E` embed helper and hybrid-command conventions. Keep responses within Discord title, field and embed limits; truncate long source safely and use a text attachment only where appropriate. Do not duplicate existing PyPI/docs/PEP/Stack Overflow commands. Prefer adding the new cog while leaving `bot/cogs/python_tools.py` untouched; only move an existing command if regression tests prove exact compatibility.

- [x] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/test_python_tools.py tests/test_programming_toolkit.py`  
Expected: all new and compatibility tests pass.

- [x] **Step 5: Run affected integration checks**

Run: `python -m compileall -q bot main.py` and `python -m pyflakes bot main.py`  
Expected: the new auto-loaded cog compiles and lints cleanly.

- [x] **Step 6: Commit the passing deliverable**

```bash
git add bot/cogs/programming_tools.py README.md docs/FEATURES.md docs/SETUP.md tests/test_python_tools.py tests/test_programming_toolkit.py
git commit -m "feat: expose advanced developer toolkit commands"
```

## Unresolved product decisions

- Whether the optional Black formatter should be installed by default or documented as an optional extra. Recommendation: keep it optional to avoid increasing the bot's mandatory dependency set.
