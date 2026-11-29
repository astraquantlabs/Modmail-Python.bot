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

Do not commit `.env`, bot tokens, user data, logs or transcripts. If a token is exposed, reset it immediately in the Developer Portal. Startup validates required token presence, supported storage backend, optional owner ID, shutdown interval, URL values and configured file paths before connecting to Discord. It also creates the selected storage directory when missing and checks that existing storage files are regular files with the required access; SQLite imports additionally require a readable legacy JSON file. Validation messages never print token values.

## Data safety and backups

The JSON backend writes its file atomically. SQLite uses WAL journaling and transactional snapshot updates. Stop the bot before making a manual backup or restoring a backup. For SQLite, copy the database only while the bot is stopped, or use SQLite's online backup API. Keep backups outside the public repository and restrict access because data can contain server configuration, moderation cases, reminders and user IDs.

If the JSON file is invalid, the bot attempts to preserve it as `<filename>.corrupt-<timestamp>` rather than silently replacing it. If the original file cannot be moved, the bot refuses to overwrite it on save.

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

## Scale and reliability limitations

The current bot uses a single process and file-backed state. It is not currently a horizontally scaled multi-process service. Do not assume that a deployment can support a particular number of guilds or members without measuring it.

Large deployments should evaluate Discord sharding, event throughput, storage contention, memory usage, API rate limits, persistent backups, monitoring and recovery. A multi-shard or multi-process design would require a deliberate shared-storage and coordination architecture; simply starting multiple copies against the same data file is not supported.
