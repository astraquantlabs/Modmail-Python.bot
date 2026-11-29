# Verification and staging test plan

Use this checklist before enabling Programming Bot in a public server. Run it in a private staging server first. Automated tests do not replace Discord gateway, permission, or load testing.

## 1. Automated checks

From the repository root, use Python 3.10 or newer:

    python -m pip install -r requirements-dev.txt
    python -m compileall -q bot runner main.py
    python -m pyflakes bot runner main.py
    python -m pytest -q

GitHub Actions repeats compile, lint and tests on Python 3.10–3.14. It also builds the runner API and all five execution images, then runs Docker integration smoke tests. Check the latest run at:

https://github.com/astraquantlabs/Modmail-Python.bot/actions/workflows/ci.yml

A green unit-test job does not prove that the bot can connect to Discord. A green runner-image job does not prove that your host's Docker installation is configured correctly.

## 2. Safe staging setup

1. Create a separate Discord application for testing. Do not use the production bot token.
2. Create a private test server with only test accounts and trusted moderators.
3. Enable Server Members Intent and Message Content Intent for the staging application.
4. Invite the bot with only the permissions needed for the tests. Do not grant Administrator as a shortcut.
5. Keep the bot role below the server owner and trusted senior staff, but above the test roles it must moderate.
6. Configure a private log channel and a private Modmail category.
7. Use a separate data file/database. Never point staging at production data.
8. Keep the .env file, tokens, logs, transcripts and backups private.

## 3. Startup, configuration and persistence

- [ ] Bot starts with a valid staging token and reports a successful gateway connection.
- [ ] Bot refuses to start with a missing or placeholder token, without printing any real token.
- [ ] Prefix and slash commands appear as expected; !help lists loaded commands.
- [ ] Restart preserves configured settings and supported feature state.
- [ ] JSON backend starts, saves, backs up and reloads.
- [ ] SQLite backend starts, passes integrity checks, saves and reloads.
- [ ] A malformed data file is preserved for recovery rather than silently overwritten.
- [ ] Startup and shutdown complete without unhandled exceptions.

Only test one bot process per data file/database.

## 4. Programming features

Run these in the private server and confirm that responses are visible only where intended:

- [ ] !codecheck — valid Python is accepted; malformed Python and top-level return are rejected.
- [ ] !formatcode — formats source when optional Black is installed and gives a clear message when it is absent.
- [ ] !explainerror — recognizes common Python errors and provides a neutral fallback for unknown errors.
- [ ] !snippet hello-python and !snippets — return the curated snippet and catalogue.
- [ ] !projectanalyze — inspect a small harmless ZIP; reject invalid, oversized and path-traversal archives.
- [ ] !codereview — report configured static findings; do not execute the source.
- [ ] !gendocs — attach a documentation draft for review.
- [ ] !dependencycheck — inspect a requirements file and a pyproject.toml without installing packages.
- [ ] !regextest — accept a simple pattern and reject malformed or potentially unsafe patterns.
- [ ] !jsonformat — format valid JSON; reject NaN, Infinity and overflowing numeric values; verify Unicode output.
- [ ] !yamlformat — use safe YAML parsing when PyYAML is installed; reject unsafe object tags and unsupported input.
- [ ] !quiz and !quizanswer — display questions and grade valid/invalid answers.
- [ ] !ghrepo, !ghissue and !ghpr — check public GitHub lookups; confirm unavailable/rate-limited responses are handled.
- [ ] Python docs, PEP, PyPI, Stack Overflow and utility commands return useful results or safe error messages.

Do not paste secrets, private source code or personal data into programming commands or external lookup services.

## 5. Moderation, automod and community safety

Use test accounts and harmless sample messages. Do not test against real members or a production server.

- [ ] Verify each moderation command's permission checks and role-hierarchy checks.
- [ ] Verify moderation cases and logs are recorded in the configured private channels.
- [ ] Verify moderation DMs are sent only after Discord confirms the action.
- [ ] Verify automod detects only the enabled rules and that exempt roles/channels behave as configured.
- [ ] Verify strike thresholds and automatic escalation in the staging server.
- [ ] Verify edited messages are checked when that rule is enabled.
- [ ] Verify raid mode can be enabled, reported and disabled by authorized staff.
- [ ] Verify anti-nuke correlates audit events to the correct target and does not punish an unverified actor.
- [ ] Verify staff permission categories independently: moderation, Modmail, automod and community.
- [ ] Verify ordinary members cannot access staff or owner-only commands.
- [ ] Verify Modmail opens a private thread, supports staff replies, closes cleanly and keeps transcripts private.
- [ ] Verify polls, suggestions, reminders, tags, welcome messages, giveaways and self-assignable roles in a test channel.

For anti-nuke and raid-guard testing, use a controlled staging server and a low-impact, reversible sequence. Never run mass deletion, mass bans, mass kicks or destructive tests in a real community.

## 6. Optional isolated code runner

The runner is separate from the Discord bot and disabled by default. Skip this section if you do not intend to offer code execution.

1. Follow runner deployment instructions in runner/README.md on a dedicated Linux host or VM.
2. Use rootless Docker where possible. Treat access to a rootful Docker socket as host-root access.
3. Keep the runner on loopback/private networking or behind TLS. Use a runner token distinct from the Discord bot token.
4. Build the API and language images using the documented Compose commands.
5. Confirm the health endpoint responds locally.
6. Configure the bot provider and enable execution only in the staging server, initially for staff.
7. [ ] Verify Python, JavaScript, C, C++ and Java return expected simple results.
8. [ ] Verify syntax errors and runtime errors return bounded output.
9. [ ] Verify source, stdin, output, CPU, memory, process and wall-time ceilings are enforced.
10. [ ] Verify concurrent requests are bounded and excess requests fail with a controlled response.
11. [ ] Verify network access is unavailable inside execution containers.
12. [ ] Verify a runner outage fails closed and does not affect other bot commands.
13. [ ] Verify code-block auto-submission remains off unless a manager explicitly enables it.

Do not weaken the runner's network, filesystem, privilege or resource restrictions to make a test pass. Do not mount the Docker socket into the Discord bot container.

## 7. Controlled load test

Do not infer capacity from the number of guilds shown in the Discord client or from a short successful test.

- Begin with one staging guild and a low command/event rate.
- Increase traffic gradually while recording CPU, memory, event-loop latency, Discord REST rate limits, storage latency, save duration, error rate and restart behavior.
- Exercise a representative mix of commands, message events, automod checks, Modmail actions and background tasks.
- Repeat with realistic data volume and the intended storage backend.
- If testing sharding, use a staging application and verify reconnects, shard readiness, command handling, background tasks and graceful shutdown.
- Stop the test if memory grows continuously, latency rises without recovery, storage errors occur, or Discord rate limits are repeatedly hit.
- Record the tested host, Python version, commit, guild count, event/command rate, duration, resource peaks and observed errors.

There is no pre-certified guild/member capacity. This application uses one Python process and a file-backed state model; horizontal multi-process operation is not supported. Treat measured results as specific to the tested host, configuration and workload.

## 8. Results record

Copy this section for each test session:

- Commit SHA:
- Test date:
- Python version:
- Host/OS:
- Storage backend:
- Staging guild count:
- Automated CI URL and result:
- Discord gateway result:
- Programming feature result:
- Moderation/automod/anti-nuke result:
- Modmail/community result:
- Runner result (if enabled):
- Load-test duration and workload:
- Peak CPU / memory:
- Errors and follow-up issues:

Mark a section complete only after recording observed results. A checklist that has not been run is not a passing test.
