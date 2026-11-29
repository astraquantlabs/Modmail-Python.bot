# Advanced programming toolkit

These tools are deterministic, local-first utilities. They do not require a paid AI provider and do not execute uploaded source code.

## Commands

| Command | Purpose |
|---|---|
| !projectanalyze with a ZIP attachment | Inspect a Python project ZIP, review Python ASTs, list dependencies and draft a README |
| !codereview with source | Run conservative static checks on Python source |
| !gendocs with a module name and source | Generate a Markdown outline of module, class and function docstrings |
| !deps with an attachment | Inspect requirements.txt or pyproject.toml without installing packages |
| !jsonfmt with JSON | Validate and format JSON |
| !yamlfmt with YAML | Validate and format YAML with safe parsing |
| !regexcheck with a pattern | Compile-check a regex; matching is not run |
| !pyquiz with an optional ID | Show one of four Python questions |
| !pyquizanswer with ID and answer | Check a quiz answer |
| !ghrepo with owner and repository | Read public repository metadata |
| !ghissue with owner, repository and number | Read a public issue |
| !ghpr with owner, repository and number | Read a public pull request |

Hybrid slash commands are also registered. Use the live help command for exact syntax and current availability.

## Upload and parsing limits

- Project ZIP upload: 2 MB compressed, at most 100 files, 5 MB total uncompressed data.
- Individual inspected source or dependency file: 256 KB.
- Project archives are inspected in memory and are never extracted to disk.
- Absolute paths, parent-directory traversal, Windows-style path separators and symbolic links are rejected.
- Only .py, requirements.txt, requirements-dev.txt and pyproject.toml files are inspected.
- JSON and YAML command input is limited to 20 KB.

## Static review scope

The Python AST checks flag selected patterns such as eval, exec, os.system, pickle deserialization, subprocess with shell=True, bare exception handlers and missing docstrings. These checks are deliberately conservative. They are not a complete security audit, do not prove code is safe, and may miss defects.

No source is imported, evaluated or executed. Project analysis does not install dependencies.

## Regex safety

The regex command checks whether Python can compile the expression. It intentionally does not run matches against user-controlled text. This avoids running potentially expensive backtracking patterns in the Discord bot process.

## YAML safety and optional dependency

YAML support uses yaml.safe_load and yaml.safe_dump; arbitrary Python object constructors are not enabled. Install the optional package with:

    python -m pip install PyYAML

If PyYAML is not installed, the command returns an explanatory message and the rest of the bot continues to work.

## TOML compatibility

Python 3.11+ uses the standard-library tomllib. Python 3.10 installs the conditional tomli dependency from requirements.txt.

## GitHub integration

GitHub commands use fixed HTTPS API endpoints and perform read-only GET requests. They do not create issues, comment, change repositories or merge pull requests. Public repositories work without credentials. To increase API rate limits, configure a dedicated read-only token in the bot host environment:

    GITHUB_TOKEN=github_pat_your_read_only_token

Grant only public repository read access. Never use a Discord bot token as a GitHub token. GitHub response text is treated as untrusted and bounded before display.

## Quiz coverage

The current quiz bank contains four introductory Python questions. It is intentionally small and deterministic; additional reviewed questions can be added to bot/services/programming/advanced.py.
