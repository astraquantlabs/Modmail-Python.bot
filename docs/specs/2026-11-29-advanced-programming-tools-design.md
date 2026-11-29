# Task 10 — Advanced Programming Tools

**Project:** Programming Bot  
**Repository:** `astraquantlabs/Modmail-Python.bot`  
**Base branch:** `task-9-moderation-intelligence`  
**Status:** Approved design specification

## 1. Objectives

Expand Programming Bot into a comprehensive programming assistant for Discord communities. The implementation contains two independent, independently testable modules:

1. **Developer Toolkit** — programming utilities that work without a code execution service.
2. **Code Runner** — safely execute supported programming languages through external or self-hosted isolated execution services.

Both modules must preserve existing installations and existing programming commands.

## 2. Developer Toolkit

Provide:
- Python syntax validation.
- Python code formatting, with formatter availability documented/configurable.
- Programming error explanations.
- Reusable code snippets.
- Python package lookup through PyPI.
- Python documentation and PEP lookup.
- Stack Overflow search.
- Unicode character information.
- Existing Discord Snowflake and Zen of Python utilities.

Existing commands in `bot/cogs/python_tools.py` must remain compatible.

## 3. Code Runner

### Initial languages

- Python
- JavaScript (Node.js)
- C
- C++
- Java

Language runtime/compiler versions must be pinned or explicitly documented by the runner release.

### Submission methods

- Slash command: `/run`.
- Prefix command: `!run` (respecting the configured prefix).
- One fenced code-block message, when enabled by the server.
- Source-file attachments: `.py`, `.js`, `.c`, `.cpp`, `.java`.

### Standard input and results

Users can supply standard input (`stdin`). The source and stdin fields must remain separate.

Results report execution status, stdout, stderr, duration, and exit code when available. Timeouts, compilation failures, provider failures, and resource-limit termination must have distinct user-facing outcomes. Output is bounded and must be truncated safely or attached when the configured Discord limits require it.

No interactive terminal sessions are included in this task.

## 4. Execution Provider Architecture

Define a common provider interface with two implementations:

- **External API provider:** configurable endpoint and authentication; no hardcoded credentials; request/response validation; connection and request timeouts; actionable provider errors.
- **Self-hosted runner provider:** runner service included in this repository, Docker-based deployment, and independent deployment; documented health endpoint and configurable execution limits.

Both providers expose the same normalized execution request/result model. The bot must not execute submitted code with local `eval`, `exec`, or host shell/subprocess execution.

## 5. Security Requirements

The self-hosted runner must enforce:
- Strong process/container isolation.
- Non-root execution.
- No network access from submitted programs by default.
- CPU, memory, process-count, execution-time, source-size, stdin-size and output-size limits.
- Temporary filesystem isolation and automatic cleanup.
- No access to bot tokens, runner credentials, environment secrets or host files.
- Authenticated bot-to-runner requests.
- Per-user and per-server rate limits.
- Safe handling of malformed source and provider responses.

Docker alone is not a complete security boundary. Deployment documentation must state the threat model, runtime privileges, isolation assumptions and operational risks. The bot process and runner must be separate services; never mount a privileged container-runtime socket into the Discord bot container.

## 6. Permissions and Configuration

Each server owner can configure code execution access:
- Everyone.
- Selected Discord roles.
- Staff only.

Additional controls:
- User execution cooldown.
- Server-wide execution quota.
- Maximum execution duration.
- Maximum output size.
- Allowed languages.
- Code-block submission enable/disable.
- Runner enable/disable.

Developer Toolkit commands remain usable when code execution is disabled or unavailable. Hard safety ceilings must not be overridable by server settings.

## 7. Proposed Repository Structure

The implementation must preserve observed repository conventions. The following paths are proposed and may be adjusted to fit the existing code:

```text
bot/
  cogs/
    python_tools.py
    programming_tools.py
    code_runner.py
  services/
    programming/
      toolkit.py
      formatting.py
      explanations.py
      snippets.py
      limits.py
      providers/
        base.py
        external.py
        self_hosted.py

runner/
  api/
  sandbox/
  languages/
    python/
    javascript/
    c/
    cpp/
    java/
  Dockerfile
  docker-compose.yml

tests/
  test_programming_toolkit.py
  test_execution_providers.py
  test_runner_api.py
  test_runner_security.py
  test_code_runner.py
```

## 8. Compatibility

- Preserve existing bot installations and commands.
- Keep the runner optional; the bot must start when no runner is configured.
- Do not make external services mandatory for the developer toolkit.
- Do not expose provider credentials in Discord responses or logs.
- Keep runner configuration optional.
- Avoid unnecessary dependencies and database migrations.
- Preserve the existing JSON and SQLite storage backends.

## 9. Testing Requirements

Tests must cover:
- Syntax validation, formatting, explanations and snippets.
- Provider request and response validation.
- All five language adapters.
- Standard input handling.
- Timeouts and oversized output.
- Permission enforcement.
- Cooldowns and quotas.
- Malformed requests and runner unavailability.
- Isolation configuration and security-related failure cases.
- Compatibility with existing commands and storage.

No test may execute untrusted submitted code directly on the bot host or ordinary test runner. Runner integration tests must use the isolated runner boundary and must be explicitly gated where container runtime support is required.

## 10. Documentation

Update:
- `README.md`
- `.env.example`
- `docs/SETUP.md`
- `docs/OPERATIONS.md`
- `docs/FEATURES.md`
- `docs/SECURITY_MODEL.md`

Add the developer toolkit command reference, runner deployment guide, external provider contract, self-hosted Docker deployment guide, security/resource-limit documentation and troubleshooting instructions.

## 11. Acceptance Criteria

Task 10 is complete only when:
1. Existing programming utilities continue working.
2. New toolkit commands have automated tests.
3. Both execution provider implementations follow the same interface.
4. All five initial languages are supported through configured providers.
5. Standard input works.
6. Slash commands, prefix commands, file attachments and configured code-block submissions work.
7. Role-based access controls work.
8. Resource limits and isolation are enforced by the runner.
9. Runner failures do not disable the rest of the bot.
10. CI passes on the project's supported Python versions.
11. Documentation accurately describes setup and security limitations.

**Scope boundary:** No interactive terminal sessions, unrestricted shell access, or execution of submitted code inside the Discord bot process.
