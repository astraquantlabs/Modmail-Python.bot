# Sandboxed Code Runner Implementation Plan

> **For agentic workers:** Use the host's available task-by-task implementation workflow. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional, isolated multi-language execution service and integrate it into Programming Bot through interchangeable external and self-hosted providers.

**Architecture:** The bot submits normalized requests to an authenticated provider interface and never runs submitted code locally. The self-hosted HTTP runner launches one disposable, network-disabled container per submission using fixed language adapters and hard resource limits. The same documented JSON API contract is used by external-compatible services and the self-hosted service.

**Tech Stack:** Python 3.10–3.14, discord.py, aiohttp, aiohttp.web, Docker with a rootless runtime recommended, pytest, Docker Compose.

## Global Constraints

- Preserve existing bot installations and existing commands.
- The runner is optional; bot startup must succeed when it is not configured.
- The bot process must never call `eval`, `exec`, or a host shell/subprocess to run submitted source.
- Runner and Discord bot are separate services. Never mount a privileged container-runtime socket into the Discord bot container.
- The runner must run source only inside disposable, isolated execution containers, with no network access by default, non-root UID, read-only root filesystem, dropped capabilities, no-new-privileges, process/CPU/memory/time/output limits, temporary filesystem and automatic cleanup.
- Build commands must be fixed per allowlisted language; never interpolate submitted code into a shell command.
- Never pass bot tokens, provider credentials or host secrets into execution containers.
- Source, stdin, response and log sizes must be bounded.
- Provider failures must not prevent the bot from loading other cogs or using the Developer Toolkit.
- No interactive terminal sessions, unrestricted shell access, or host execution.
- Existing CI runs compileall, Pyflakes and pytest on Python 3.10–3.14.

---

### Task 1: Shared execution contract and external API provider

**Files:**
- Create: `bot/services/programming/providers/__init__.py`
- Create: `bot/services/programming/providers/base.py`
- Create: `bot/services/programming/providers/http_common.py`
- Create: `bot/services/programming/providers/external.py`
- Create: `tests/test_execution_providers.py`

**Interfaces:**
- Produces immutable `ExecutionRequest(language: str, source: str, stdin: str)`.
- Produces immutable `ExecutionResult(status: str, stdout: str, stderr: str, duration_ms: int | None, exit_code: int | None)`.
- Produces `ExecutionProvider.execute(request: ExecutionRequest) -> ExecutionResult`.
- External API contract: `POST /v1/execute` with JSON `language`, `source`, and `stdin`; JSON response contains `status`, `stdout`, `stderr`, `duration_ms`, and `exit_code`. The configured endpoint may include a path prefix; the client appends `/v1/execute` without discarding that prefix.
- Authentication is a configured bearer token; it is never logged or returned to Discord.

- [x] **Step 1: Add focused failing tests**

Test request/result serialization; reject unsupported language identifiers before network I/O; valid normalized response; missing or incorrectly typed response fields; unknown status; non-JSON response; HTTP 401/403, 429, 5xx and timeout; oversized response; connection failure; token redaction in captured logs.

- [x] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/test_execution_providers.py`  
Expected: import failures for the provider contract and adapter.

- [x] **Step 3: Implement the minimum behavior**

Define the allowlist `python`, `javascript`, `c`, `cpp`, `java`. Use the bot's shared `aiohttp.ClientSession`; set explicit connection/total timeouts and bounded response reads. Normalize known HTTP and provider errors into typed exceptions that do not include authorization headers. Do not retry non-idempotent execution requests automatically. The external adapter accepts only the documented JSON contract; provider-specific transformations require a separate adapter rather than unsafe guesswork.

- [x] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/test_execution_providers.py`  
Expected: all provider contract and failure-path tests pass using mocked HTTP responses.

- [x] **Step 5: Run affected integration checks**

Run: `python -m compileall -q bot/services/programming` and `python -m pyflakes bot/services/programming`  
Expected: provider package compiles and lints cleanly.

- [x] **Step 6: Commit the passing deliverable**

```bash
git add bot/services/programming/providers tests/test_execution_providers.py
git commit -m "feat: add normalized code execution provider interface"
```

### Task 2: Self-hosted isolated runner API and language images

**Files:**
- Create: `runner/__init__.py`
- Create: `runner/requirements.txt`
- Create: `runner/api/__init__.py`
- Create: `runner/api/main.py`
- Create: `runner/api/models.py`
- Create: `runner/sandbox/__init__.py`
- Create: `runner/sandbox/engine.py`
- Create: `runner/sandbox/languages.py`
- Create: `runner/images/python/Dockerfile`
- Create: `runner/images/javascript/Dockerfile`
- Create: `runner/images/c/Dockerfile`
- Create: `runner/images/cpp/Dockerfile`
- Create: `runner/images/java/Dockerfile`
- Create: `runner/docker-compose.yml`
- Create: `runner/.dockerignore`
- Test: `tests/runner/test_runner_api.py`
- Test: `tests/runner/test_runner_security.py`
- Test: `tests/runner/test_language_adapters.py`
- Test: `tests/test_runner_docs.py` (created in Task 6)

**Interfaces:**
- Produces an authenticated `POST /v1/execute` endpoint implementing the Task 1 JSON contract.
- Produces `GET /health` returning service readiness only; it must not expose credentials, host paths, environment variables or runtime internals.
- Produces `ContainerEngine.run(language, source, stdin, limits) -> ExecutionResult`.
- Language adapters map only the five allowlisted languages to fixed image names and fixed argument arrays. C/C++/Java compile and run within the same disposable container.

- [x] **Step 1: Add focused failing tests**

Test request schema validation; missing/invalid bearer token; unsupported language; source/stdin size rejection; each language maps to a fixed image and fixed command; source text cannot alter the runtime command; container timeout; output truncation; nonzero compiler exit; cleanup after success, timeout and engine failure; health response contains no sensitive host data.

- [x] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/runner`  
Expected: import failures for the runner API and sandbox modules.

- [x] **Step 3: Implement the minimum behavior**

Use aiohttp.web, already present in the bot dependency set, for the runner API. Authenticate every execution request with a dedicated runner secret and compare secrets without timing-sensitive ordinary string comparison. Create one ephemeral container per execution. Use a rootless container runtime where supported; apply `--network none`, non-root UID, `--read-only`, `--cap-drop ALL`, `no-new-privileges`, default seccomp, PID limit, CPU and memory limits, bounded tmpfs, and no host mounts. Feed source and stdin as structured input to a fixed in-container wrapper; never place source in the runtime command string. Apply a wall-clock timeout and terminate the container when the deadline or output cap is reached. Ensure cleanup runs in a finally path. Pin image versions/digests for releases and document update procedures.

- [x] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/runner`  
Expected: unit tests pass with a fake container engine; no submitted program runs on the host.

- [x] **Step 5: Run isolated integration checks**

Run: `docker compose -f runner/docker-compose.yml build`  
Then run the explicitly gated container integration suite: `RUNNER_DOCKER_TESTS=1 python -m pytest -q tests/runner`  
Expected: all five images build; bounded smoke programs return expected stdout; stdin is passed separately; timeout and output-limit tests terminate; disposable containers are removed. If Docker is unavailable, report these integration checks as not run rather than passing.

- [x] **Step 6: Commit the passing deliverable**

```bash
git add runner tests/runner
git commit -m "feat: add isolated multi-language execution runner"
```

### Task 3: Self-hosted provider adapter and runner configuration

**Files:**
- Create: `bot/services/programming/providers/self_hosted.py`
- Modify: `bot/config.py`
- Modify: `.env.example`
- Test: `tests/test_execution_providers.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces `SelfHostedRunnerProvider`, implementing the same `ExecutionProvider.execute` contract as `ExternalAPIProvider`.
- Adds optional configuration for provider type, endpoint, bearer token and request timeout.
- Empty runner configuration means disabled; it must not prevent bot startup.

- [x] **Step 1: Add focused failing tests**

Test absent configuration leaves the runner disabled; external/self-hosted selection builds the correct adapter; malformed endpoint and invalid timeout produce safe configuration errors; missing runner token disables self-hosted execution with a clear status; bot startup does not require runner settings; secrets are absent from diagnostics.

- [x] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/test_execution_providers.py tests/test_config.py`  
Expected: failures for the missing optional provider configuration and self-hosted adapter.

- [x] **Step 3: Implement the minimum behavior**

Keep execution configuration separate from Discord token configuration. Reuse the common HTTP transport and normalized JSON contract. Validate only the configuration values the service consumes. Do not include secrets in config reprs, logs, health output or error strings. Runner settings are optional and default to disabled.

- [x] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/test_execution_providers.py tests/test_config.py`  
Expected: all configuration and provider-selection tests pass.

- [x] **Step 5: Run affected integration checks**

Run: `python -m compileall -q bot main.py` and `python -m pyflakes bot main.py`  
Expected: bot remains importable without any runner environment variables.

- [x] **Step 6: Commit the passing deliverable**

```bash
git add bot/config.py bot/services/programming/providers/self_hosted.py .env.example tests/test_execution_providers.py tests/test_config.py
git commit -m "feat: configure optional self-hosted execution provider"
```

### Task 4: Per-guild access policy, limits and storage compatibility

**Files:**
- Create: `bot/services/programming/limits.py`
- Modify: `bot/store.py`
- Modify: `bot/sqlite_store.py` only if its shared validation/default handling requires a corresponding change
- Test: `tests/test_code_runner.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces pure policy helpers for access modes `everyone`, `roles`, and `staff`.
- Adds a nested `programming` settings object to guild defaults: runner enabled state, access mode, allowed role IDs, code-block setting, enabled languages, cooldown and quota values.
- Produces an in-memory limiter keyed by guild and user, with per-user cooldown and per-guild rolling-window quota. It must enforce global hard ceilings regardless of guild configuration.

- [x] **Step 1: Add focused failing tests**

Test all access modes; owner/admin/staff behavior; role allowlist match and mismatch; empty role allowlist; unknown mode; missing settings migration; malformed programming settings rejection; JSON and SQLite defaults; per-user cooldown; per-guild quota; separate guild counters; time-window expiry; restart-reset behavior of in-memory counters; hard ceilings cannot be raised by guild settings.

- [x] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/test_code_runner.py tests/test_config.py`  
Expected: failures for missing settings, policy helpers and limiter.

- [x] **Step 3: Implement the minimum behavior**

Use the existing `GUILD_DEFAULTS` and storage validation pattern so old JSON/SQLite records receive defaults without a migration. Reuse `bot.has_staff_permission(member, "programming")` for staff mode. Role mode uses stored role IDs. Keep counters in memory and explicitly document that they reset when the bot restarts; do not claim distributed quota enforcement. Validate role IDs as positive unique integers and validate configured values against hard-coded safety ceilings.

- [x] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/test_code_runner.py tests/test_config.py`  
Expected: access, migration, validation and limiter tests pass for both storage backends.

- [x] **Step 5: Run affected integration checks**

Run: `python -m pytest -q tests/test_store.py tests/test_sqlite_store.py tests/test_code_runner.py tests/test_config.py`  
Expected: existing storage behavior and all new settings tests pass.

- [x] **Step 6: Commit the passing deliverable**

```bash
git add bot/services/programming/limits.py bot/store.py bot/sqlite_store.py tests/test_code_runner.py tests/test_config.py
git commit -m "feat: add per-server code execution access policies"
```

### Task 5: Discord execution commands and code-block submissions

**Files:**
- Create: `bot/cogs/code_runner.py`
- Modify: `bot/core.py` only if listener dispatch or command processing requires a narrowly scoped integration change
- Test: `tests/test_code_runner.py`

**Interfaces:**
- Produces slash command `/run` and prefix command `<prefix>run`, both calling the same service entry point.
- Supports code string or one supported source attachment, plus a separate optional stdin field.
- Produces a cog listener for one fenced code block per message when enabled in that guild.
- Produces owner/manager configuration commands for runner enablement, access mode, role allowlist, allowed languages, code-block submissions, cooldown and quota.
- Uses Task 1 provider/result types and Task 4 access/limit services.

- [ ] **Step 1: Add focused failing tests**

Test slash/prefix wrapper calls; source string vs attachment precedence; each allowed file extension; unsupported extension; attachment size cap; missing code; stdin preservation; no provider configured; provider timeout/failure; permission denial; cooldown/quota denial; configured and unconfigured code-block behavior; ignore bots, DMs, messages containing commands, multiple fenced blocks, unknown language fences, and oversized messages; output and embeds stay within Discord limits; user content cannot create mentions.

- [ ] **Step 2: Verify the relevant failure**

Run: `python -m pytest -q tests/test_code_runner.py`  
Expected: failures for the absent cog and command/listener wrappers.

- [ ] **Step 3: Implement the minimum behavior**

Keep command parsing separate from provider execution. For message submissions, accept exactly one fenced block occupying the message body apart from surrounding whitespace; require an allowlisted language label and per-guild opt-in. Never auto-run attachments or ordinary un-fenced text. Reject code submissions while the runner is disabled. Defer interactions before network calls. Use `discord.AllowedMentions.none()`. Return concise status, bounded stdout/stderr and timing; attach output only within a strict byte cap. Do not expose provider URLs containing credentials or runner secrets. Configuration commands require Manage Server and use Discord role IDs, not role names.

- [ ] **Step 4: Verify the focused pass**

Run: `python -m pytest -q tests/test_code_runner.py`  
Expected: all command, listener, access and result-rendering tests pass using fake providers and fake Discord contexts.

- [ ] **Step 5: Run affected integration checks**

Run: `python -m compileall -q bot main.py`, `python -m pyflakes bot main.py`, and `python -m pytest -q`  
Expected: all existing and new tests pass; bot loads with runner disabled.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add bot/cogs/code_runner.py bot/core.py tests/test_code_runner.py
git commit -m "feat: add Discord code execution commands"
```

### Task 6: Deployment, security documentation and full verification

**Files:**
- Modify: `README.md`
- Modify: `.env.example`
- Modify: `docs/SETUP.md`
- Modify: `docs/OPERATIONS.md`
- Modify: `docs/FEATURES.md`
- Modify: `docs/SECURITY_MODEL.md`
- Modify: `.github/workflows/ci.yml` only for safe unit checks or explicit runner build checks
- Create: `runner/README.md`
- Create: `tests/test_runner_docs.py`
- Test: all toolkit, provider, runner and existing test suites

**Interfaces:**
- Documentation describes the exact environment variables, `POST /v1/execute` contract, `GET /health`, authentication, deployment, supported languages and limits.
- The main bot remains deployable without Docker and without any runner provider.
- The self-hosted runner has its own Docker Compose deployment and health check.

- [ ] **Step 1: Add documentation and CI assertions**

Add tests that required runner settings are documented, the supported language list is consistent, and the security docs state that the bot never executes code locally. Add a CI workflow job for building runner images only if the workflow can do so without exposing secrets or granting unnecessary permissions.

- [ ] **Step 2: Verify documentation/test failures**

Run: `python -m pytest -q tests/test_runner_docs.py`  
Expected: the new documentation assertions fail until all required deployment and security sections are present.

- [ ] **Step 3: Implement documentation and CI changes**

Document both deployment modes, the standard API contract, authentication setup, rootless runtime recommendation, container privilege risks, no-network policy, resource limits, image updates, health checks, logs, cleanup, troubleshooting and the fact that rate-limit counters reset after bot restart. Explain that third-party external services have their own retention/privacy terms. Do not claim production-grade security from Docker flags alone.

- [ ] **Step 4: Verify focused and full tests**

Run: `python -m pytest -q tests/test_runner_docs.py` and then `python -m pytest -q`  
Expected: documentation checks and the complete repository test suite pass.

- [ ] **Step 5: Run the repository CI commands**

Run:
```bash
python -m compileall -q bot main.py runner
python -m pyflakes bot main.py runner
python -m pytest -q
```
Expected: compile, lint and all unit tests pass on the local supported environment. GitHub CI must pass on Python 3.10–3.14. Docker image builds and gated runtime tests must be reported separately from Python unit tests.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add README.md .env.example docs/SETUP.md docs/OPERATIONS.md docs/FEATURES.md docs/SECURITY_MODEL.md runner/README.md .github/workflows/ci.yml tests/test_runner_docs.py
git commit -m "docs: document code runner deployment and security"
```

## Unresolved product decisions

- **External provider compatibility:** the plan defines a stable JSON contract. An external provider must implement it or receive a dedicated adapter. No specific commercial provider is selected.
- **Resource defaults:** recommend a short wall-clock timeout, per-language memory ceilings, strict source/stdin/output byte caps and a modest per-user cooldown. Exact numerical defaults should be reviewed against the Java runtime image and hosting capacity before release; server settings may lower but never exceed hard safety ceilings.
- **Code-block opt-in default:** recommendation is disabled until a server manager enables it, to prevent unexpected execution from ordinary chat messages.
- **Access default:** recommendation is staff-only until a server manager explicitly selects everyone or selected roles.
- **Runner default:** disabled until a provider endpoint and authentication secret are configured.
- **Runtime engine:** Docker is the documented deployment target; rootless Docker is recommended. Podman compatibility should be treated as a separate verified target, not assumed.
