Plan: docs/plans/2026-11-29-developer-toolkit.md; docs/plans/2026-11-29-sandboxed-code-runner.md


Verification update — 2026-11-29:
- The historical verification entries below describe earlier commits; they are not evidence that the current HEAD passed CI.
- Current HEAD inspected: eb51575520be1ef47a5d2599a3747440449f0ae0.
- Local checks against the supplied source snapshot: compileall passed; advanced programming tests passed (26); runner tests passed (25), with 8 skipped.
- The full local pytest run could not collect because discord.py is not installed in the execution environment. Installing requirements-dev was attempted but PyPI access failed due to DNS/network unavailability.
- Pyflakes was not available locally for the same dependency-install limitation.
- Current HEAD had no reported status checks or associated workflow runs when inspected. A fresh push-triggered CI run is required before the current source can be called fully verified.

Developer Toolkit:
Task 1: complete — deterministic programming utility services and focused tests are implemented.
Task 2: complete — Discord developer toolkit commands and documentation are implemented.

Sandboxed Code Runner:
Task 1: complete — immutable execution request/result contract and authenticated external HTTPS provider adapter.
Task 2: complete — authenticated aiohttp API, five language images, disposable Docker execution, network-disabled/non-root/read-only containers, hard resource limits, output/time bounds and cleanup.
Task 3: complete — optional self-hosted/external provider configuration, startup wiring and secret-safe status.
Task 4: complete — per-guild staff/role/everyone policies, backward-compatible JSON/SQLite settings, per-user cooldown and per-guild hourly quotas with hard ceilings.
Task 5: complete — hybrid /run and prefix run commands, source attachment validation, optional single-fence code-block listener, manager configuration commands, provider-only execution, bounded Discord responses and mention suppression.
Task 6: complete — runner deployment guide, setup/operations/security documentation and documentation contract tests.

Verification on main:
- Latest verified commit: `6dcc40a917dd6cf6ff3fd5190fc19405896b1d93`.
- GitHub Actions compile, Pyflakes and test matrix passed on Python 3.10, 3.11, 3.12, 3.13 and 3.14.
- Sampled Python 3.11 test run: 315 passed, 8 skipped, 1 existing dependency deprecation warning.
- Docker CI built the API and all five language images; real isolated-container integration tests: 8 passed.
- Optional runner configuration was tested with disabled, external and self-hosted modes; short bearer tokens fail closed without stopping normal bot startup.
- Runner remains optional; the bot starts and operates without Docker or provider configuration.
- Resource limits: Python/JavaScript/C/C++ 256 MiB; Java 512 MiB; 10 seconds; 1 CPU core; 64 processes; 16 KB combined output; 32 KB source; 16 KB stdin.
- All work in this implementation sequence was committed directly to `main`; no new feature branches or pull requests were created.


Advanced Programming Features — Task 11:
- Complete — bounded ZIP/Python project inspection without extraction or code execution; traversal, symlink, entry-count, per-file and total-size checks.
- Complete — AST-based Python review for dynamic execution, shell invocation, unsafe deserialization/YAML loading, mutable defaults, bare excepts, oversized functions, excessive parameters and complex branching.
- Complete — README-style API documentation draft generation from Python syntax trees and docstrings.
- Complete — requirements.txt and pyproject.toml dependency-name inspection; no dependency installation or vulnerability claims.
- Complete — read-only GitHub repository, issue and pull-request lookups against fixed api.github.com endpoints; optional GITHUB_TOKEN for authenticated rate limits.
- Complete — bounded JSON formatting, optional PyYAML safe parsing with anchors/aliases disabled, and conservative regex compile/match checks.
- Complete — deterministic Python fundamentals quiz and answer checking.
- Complete — advanced command cog, README/feature documentation, optional environment configuration, and regression tests.

Task 11 verification on main:
- Verified commit before documentation-only follow-up: 2f315f304a7d4427f0dcc079c8bb033517fbf6be.
- GitHub Actions CI passed on Python 3.10, 3.11, 3.12, 3.13 and 3.14; Python 3.11 reported 328 passed, 8 skipped, 1 dependency deprecation warning.
- Compileall and Pyflakes passed on the same CI run.
- Docker runner API and all five language images built successfully; real isolated-container smoke tests passed.
- No new dependencies were added. YAML is optional (PyYAML); TOML parsing on Python 3.10 uses optional tomli if installed.
- All Task 11 changes were committed directly to main. No branches or PRs were created by this work.
