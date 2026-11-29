# Security model and safe operation

## Permission boundaries

- The bot should be granted only the Discord permissions needed by enabled features.
- Place its role above roles it must moderate, but below the server owner and trusted high-level staff roles where possible.
- Moderation commands enforce both moderator-to-target and bot-to-target role hierarchy checks.
- Never grant Administrator solely to make setup easier.

## Anti-nuke behaviour

- Destructive events are correlated to recent audit-log entries by action and exact target ID.
- If an event cannot be correlated, it is ignored rather than attributed to the newest unrelated audit entry.
- The server owner and configured bot owners are protected from automatic anti-nuke punishment.
- A bot addition is treated as unauthorised only when the inviter is verified and lacks both Manage Server and Administrator.
- If the inviter cannot be verified, no automatic kick is attempted; the configured bot owner is notified.
- Thresholds are configurable in `bot/config.py`. Review them for the size and moderation model of each server.

Anti-nuke is a protective heuristic, not a guarantee. Discord audit-log delivery can be delayed, permissions can change, and no automated system can reliably infer intent in every case. Keep human moderators and backups.

## Data and privacy

The JSON data file may contain server IDs, user IDs, moderation reasons, reminders and feature settings. Modmail transcripts and message logs can contain personal information.

- Keep `.env`, data files, backups, logs and transcripts out of public repositories.
- Restrict access to moderation and transcript channels.
- Tell members what moderation and message data your server records.
- Set a retention policy and delete old data when it is no longer needed.
- Back up the data file privately and stop the bot before manual restore operations.

## Reporting vulnerabilities

Do not post bot tokens, private transcripts, or exploitable details in public issues. Follow the private reporting instructions in [SECURITY.md](../SECURITY.md).


## Optional code execution trust boundary

The isolated runner is optional and disabled by default. The Discord bot never executes submitted source code locally; it sends a bounded request to a separately operated provider. The self-hosted runner accepts authenticated requests and launches one disposable container for each execution.

Execution containers are configured with:

- Network disabled, non-root execution UID and a read-only root filesystem.
- All Linux capabilities dropped, no-new-privileges and the default Docker seccomp profile.
- Fixed language-specific images and fixed command arguments; user source is passed as structured input, never interpolated into a shell command.
- Hard CPU, memory, process, wall-clock, source, stdin and combined-output limits.
- A fresh container and cleanup attempt for each request; no host directories or secrets are mounted into execution containers.

The runner API bearer token is a sensitive credential. Keep it separate from the Discord token, use HTTPS or private networking for remote access, rotate it if exposed, and never log or publish it. The runner API requires Docker socket access; access to a rootful Docker socket is effectively host-root access. Prefer rootless Docker on a dedicated host or VM. Never mount the Docker socket into the Discord bot container or enable privileged mode/host networking for execution containers.

Container isolation is defense in depth, not a guarantee against every kernel or runtime vulnerability. Treat programs as hostile. For higher-risk public execution, use a dedicated disposable VM boundary and keep the host kernel, Docker Engine and language images patched. Review [runner deployment guidance](../runner/README.md) before enabling execution.

Server access policy defaults to staff. Server managers may choose staff, explicit role allowlists or everyone, but the runner's global hard ceilings cannot be raised. Code-block auto-submission is off by default. Per-user cooldown and per-guild hourly quota are in-memory bot-process controls that reset on restart; they are not distributed enforcement. The runner API independently limits concurrent jobs.

If the provider is external, review its retention, logging, privacy, deletion and subprocessors terms before sending submissions; the project cannot control a third-party provider’s data handling. Do not send credentials, secrets or private source code to a provider unless your policy explicitly allows it. If the provider is absent or unavailable, execution should fail closed and other bot functionality should continue. Do not add local `eval`, `exec`, host shell execution or a fallback that runs submitted source inside the bot process.


The execution container is **network-disabled** (`--network none`) and cannot make outbound or inbound network connections.
