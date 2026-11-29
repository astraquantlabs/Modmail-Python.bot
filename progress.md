Plan: docs/plans/2026-11-29-developer-toolkit.md; docs/plans/2026-11-29-sandboxed-code-runner.md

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
