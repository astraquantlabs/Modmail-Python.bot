# Operations and troubleshooting

This guide is for people self-hosting Programming Bot. JSON is the default storage backend for compatibility with existing installations. An optional SQLite backend is available using Python's standard library; no database server is required.

For initial installation, see [SETUP.md](SETUP.md).

## Runtime requirements

- Python 3.10 or newer.
- A Discord application and bot token.
- Dependencies listed in `requirements.txt`.
- Persistent storage for the configured data file or database.

Enable Server Members Intent and Message Content Intent in the Discord Developer Portal. Invite the bot with only the permissions needed by enabled features. Moderation, Modmail setup and anti-nuke require additional permissions such as Manage Messages, Moderate Members, Kick Members, Ban Members, Manage Channels and View Audit Log. The bot's role must be above roles it needs to manage.

## Configuration

Supported environment variables and defaults are documented in [.env.example](../.env.example).

- `PREFIX`: prefix command prefix (default `!`); `$setup` remains reserved for the setup command.
- `OWNER_ID`: your Discord user ID for owner-only controls.
- `DATA_FILE`: JSON data path and SQLite import source (default `data/pydis_data.json`).
- `STORAGE_BACKEND`: `json` (default) or `sqlite`.
- `SQLITE_FILE`: SQLite database path (default `data/pydis_data.sqlite3`).
- `DISABLED_COGS`: comma-separated optional cogs to skip at startup.
- `SHARDING_ENABLED`: `false` (default) uses one shard; `true` asks Discord for the recommended automatic shard count.

Do not commit `.env`, bot tokens, user data, logs or transcripts. If a token is exposed, reset it immediately in the Developer Portal. Startup validates required token presence, supported storage backend, optional owner ID, shutdown interval, URL values and configured file paths before connecting to Discord. It also creates the selected storage directory when missing and checks that existing storage files are regular files with the required access; SQLite imports additionally require a readable legacy JSON file. Validation messages never print token values.

## Data safety and backups

The JSON backend writes its file atomically. SQLite uses WAL journaling and transactional snapshot updates. Both backends create a timestamped startup backup in a `backups/` directory beside the active storage file and retain the newest seven backups by default. Backup creation is best-effort for JSON (a failure is logged); SQLite startup verifies the database and creates its backup before the bot continues. Backups can contain server configuration, moderation cases, reminders and user IDs: keep them outside the public repository and restrict filesystem access.

You can also request a backup from the storage object in Python with `store.backup()`; pass a directory and `keep=7` to change its destination and retention count. JSON backups are copied atomically. SQLite backups use the SQLite online backup API, so the resulting database is transactionally consistent even when the bot is running. Restore only while the bot is stopped: preserve the current file first, then replace the active JSON file or SQLite database with a verified backup.

`store.integrity_check()` validates the in-memory JSON state or runs SQLite `PRAGMA integrity_check` and validates the stored state payload. SQLite performs this check during startup.

If the JSON file is invalid, the bot attempts to preserve it as `<filename>.corrupt-<timestamp>` rather than silently replacing it. If the original file cannot be moved, the bot refuses to overwrite it on save. SQLite refuses to load malformed state payloads and does not overwrite them. When switching from JSON to SQLite, the first import validates the JSON state, leaves the original JSON file untouched, and commits the imported snapshot to SQLite; an invalid import aborts startup rather than silently initializing empty data.

Use one bot process per data file/database. Both backends retain the existing in-memory state-dictionary interface. SQLite transactions protect snapshot commits, but this is not a multi-process application architecture or a row-level ORM.

## Granular staff permissions

By default, existing Staff-role behavior is retained. A member with Manage Server can configure separate access roles for moderation, Modmail, automod and community commands:

```text
!staffperm
!staffperm set moderation @Moderators
!staffperm add moderation @SeniorModerators
!staffperm remove moderation @Moderators
!staffperm reset moderation
```

Using `set` replaces that category's legacy Staff-role fallback. The first use of `add` preserves the existing Staff role and adds the new role. Once configured, only listed roles, server administrators, the server owner and configured bot owners can use that category. An empty configured list denies ordinary staff access. Resetting the category restores the original global Staff-role behavior. Configure these permissions carefully to avoid locking staff out.

## Optional starboard

The starboard is inactive until configured by a member with Manage Server:

```text
!starboard set #starboard 3 ⭐
!starboard
!starboard disable
```

Source channels must be visible to the bot and allow Read Message History. The destination needs View Channel, Send Messages, Embed Links and Read Message History. Disabling the starboard leaves existing posts in place.

## Privacy and moderation transparency

Message logging, Modmail transcripts and moderation cases may contain personal information. Configure their channels as private, limit staff access, set a retention policy appropriate for your community, and tell members what your server records. Do not publish private transcripts or credentials.

## Troubleshooting

- **Configuration error at startup:** read each validation message, correct the named setting in `.env` or the host panel, and restart. Never paste a real token into public logs or issue reports.
- **Token missing:** create `.env` next to `main.py`, or set `DISCORD_TOKEN` in the host's environment panel.
- **Prefix commands do not respond:** enable Message Content Intent in the Developer Portal; check `PREFIX` and channel permissions.
- **Member and join events do not work:** enable Server Members Intent in the Developer Portal.
- **Moderation action fails:** check bot permissions and role position. Discord prevents bots from moderating members with equal or higher roles.
- **Modmail channel cannot be created:** check Manage Channels and category permissions; run `$setup` as the server owner or configured bot owner.
- **Anti-nuke cannot identify an actor:** grant View Audit Log. Discord audit-log events can be delayed; the bot deliberately avoids attributing an unrelated event when it cannot correlate the target. If the inviter cannot be verified, it alerts the configured owner and takes no automatic removal action.
- **A cog fails to load:** inspect startup logs, verify dependencies and check whether the cog is listed in `DISABLED_COGS`.

## Runtime health and incident diagnostics

The configured bot owner can run `!health` to view a private snapshot of gateway readiness, uptime, cached guild count, shard activity, latency, storage backend, storage size and collection counts. The output deliberately omits filesystem paths and credentials. A `starting` state means the gateway is not ready yet; `degraded` means storage diagnostics could not be collected. This command is an operational snapshot, not an external uptime monitor or a guarantee that every Discord API operation is healthy.

Unhandled gateway event exceptions are logged with the event name. Failed sends to configured log channels include the Discord HTTP status and retry-after value when available; the bot does not repeatedly retry arbitrary failures. Check these logs alongside host restarts, memory/CPU limits and Discord's service status. Keep logs private because operational metadata can reveal server IDs and activity.

The bot closes the Discord client and unloads cogs before closing its shared HTTP session and storage connection. Use the host's normal stop/restart controls and allow the process to exit cleanly before replacing data files or restoring backups.

## Sharding and gateway operations

The bot uses discord.py's auto-sharded client, but remains single-shard by default. Set `SHARDING_ENABLED=true` to let discord.py request Discord's recommended shard count during gateway startup. This is an opt-in, single-process configuration: all shards still run inside the same Python process and share the same in-memory state and storage backend. It does not provide multi-machine scaling or make concurrent processes safe.

Sharding distributes gateway guild connections across shard sessions; it does not remove command execution bottlenecks, full-snapshot storage costs, blocking work, or Discord REST rate limits. Check host memory, CPU, file descriptors, network stability and reconnect behavior before enabling it. Do not set a manual shard count unless you also design and test a coordinated shard deployment.

The runtime diagnostics method `bot.runtime_stats()` returns the configured shard count, active shard IDs, cached guild count, gateway latency when available, and process uptime. Startup and shard lifecycle logs report readiness, disconnects and resumed sessions. The cached guild count is an operational snapshot, not a billing or capacity guarantee.

Keep `SHARDING_ENABLED=false` for normal self-hosting. Before enabling sharding in production, test gateway reconnects, command execution, background tasks, automod, modmail, storage writes and shutdown on a staging application. Every shard shares one bot process; do not start multiple copies against the same JSON or SQLite file.

## Scale and reliability limitations

The current bot uses a single process and file-backed state. It is not currently a horizontally scaled multi-process service. Do not assume that a deployment can support a particular number of guilds or members without measuring it.

Both storage backends compare the serialized snapshot with the last committed snapshot and skip redundant disk writes/SQLite transactions when nothing changed. This does not remove the cost of serializing the in-memory state, and each real save still writes a full snapshot. JSON writes use compact JSON separators to reduce file size. SQLite exposes `store.stats()` for page count, free pages, journal mode, file size and collection counts; `store.maintenance()` runs `PRAGMA optimize` and a passive WAL checkpoint. Run SQLite maintenance during a quiet period and inspect the returned checkpoint tuple; a passive checkpoint does not force readers to finish.

For a live diagnostic snapshot, inspect `bot.store.stats()` from an owner-only maintenance context or a local Python debugger. It reports the backend, storage path, file size, guild count and collection sizes. Treat paths and counts as operational information and do not expose them publicly if your deployment considers them sensitive.

Large deployments should evaluate Discord sharding, event throughput, storage contention, memory usage, API rate limits, persistent backups, monitoring and recovery. A multi-shard or multi-process design would require a deliberate shared-storage and coordination architecture; simply starting multiple copies against the same data file is not supported. The SQLite backend still stores one serialized state document, so very large datasets may eventually require a normalized, indexed schema and a migration plan rather than further tuning of snapshot writes.


## Optional isolated code runner operations

The code runner is a separate service. It is not required by the Discord bot and must be configured explicitly. The bot sends requests to the provider API; it never executes submitted source on the bot host. See [runner deployment and API documentation](../runner/README.md).

Operational points:

- Deploy the runner on a dedicated Linux host or VM with Docker Engine. Rootless Docker is strongly recommended.
- The runner API needs access to a Docker socket. Access to a rootful Docker socket is effectively host-root access; never mount that socket into the Discord bot container.
- Keep the API bound to loopback/private networking. For a remote bot, use a private authenticated network or TLS reverse proxy. Do not send bearer tokens over public plain HTTP.
- Keep the runner bearer token separate from the Discord token. Rotate it immediately if exposed.
- Execution containers are disposable, non-root, read-only, network-disabled, capability-dropped and bounded by CPU, memory, process, wall-time and output limits. Do not weaken these settings or add host mounts.
- The runner API permits at most two concurrent executions. Requests over that limit receive HTTP 429; retry after a short delay rather than adding an unbounded client retry loop.
- Build and update the five language images using the exact commands in the runner guide. Rebuild after upstream security updates and pin reviewed base-image digests before production release.
- The public `/health` endpoint reports service readiness only. It is not an execution test and does not expose Docker daemon status or host details.

The Discord-side per-user cooldown and per-guild rolling hourly quota are in-memory controls. They reset when the bot restarts and are not shared across multiple bot processes. The current bot storage architecture supports one process per data file; do not claim these counters provide distributed abuse protection.

If `RUNNER_PROVIDER=external`, review that provider’s privacy policy, source-code retention, logging, subprocessors and deletion terms before sending user submissions. Do not submit credentials, production secrets, private source code or personal data unless the provider and your server’s policy explicitly permit it. If execution is not needed, set `RUNNER_PROVIDER=disabled` or leave all runner settings unset. Existing moderation, Modmail, programming utilities and other cogs continue to work without Docker or a runner service. For runner failures, inspect private runner logs locally; do not paste host diagnostics, tokens or environment dumps into public support channels.
