Plan: docs/plans/2026-11-29-developer-toolkit.md; docs/plans/2026-11-29-sandboxed-code-runner.md

Developer Toolkit:
Task 1: complete — deterministic programming utility services and focused tests are implemented. GitHub Actions CI passed on Python 3.10–3.14; the sampled Python 3.11 job reported 203 passing tests.
Task 2: complete — Discord developer toolkit commands and documentation are implemented. GitHub Actions CI passed on Python 3.10–3.14; the sampled Python 3.11 job reported 212 passing tests.

Sandboxed Code Runner:
Task 1: complete — immutable request/result contract and authenticated external HTTPS provider adapter are implemented and tested.
Task 2: complete — authenticated aiohttp runner API, five language images, disposable Docker execution, non-root/network-disabled/read-only containers, hard limits, output/time bounds, and cleanup are implemented. GitHub Actions verified all five image builds and 7 real Docker smoke tests; the latest full Python matrix reported 245 passed, 7 skipped before the final additional runner tests.
Task 3: complete — self-hosted provider adapter, optional external/self-hosted configuration, startup wiring and secret-safe status are implemented. CI passed on Python 3.10–3.14; all five Docker images built and isolated-container smoke tests passed.
Task 4: complete — staff/everyone/role policies, nested programming settings, JSON/SQLite backward-compatible defaults, hard-capped cooldowns and rolling guild quotas are implemented. Python CI passed on 3.10–3.14.
Task 5: not started — Discord execution commands and code-block submissions.
Task 6: not started — deployment documentation and full verification.
