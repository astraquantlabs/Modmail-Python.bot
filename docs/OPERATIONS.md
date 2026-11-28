# Operations and troubleshooting

This guide is for people self-hosting the bot. JSON remains the default storage backend for existing installations. An optional SQLite backend is available without adding a third-party dependency; PostgreSQL, Redis and a web dashboard are not required.

## Requirements

- Python 3.10–3.14.
- A Discord application and bot token.
- The dependencies in requirements.txt.

Install and start:

```bash
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env and set DISCORD_TOKEN and OWNER_ID.
python main.py
```

Enable Server Members Intent and Message Content Intent in the Discord Developer Portal. Invite the bot with only the permissions needed by the features you enable. Moderation, modmail setup and anti-nuke require additional permissions such as Manage Messages, Moderate Members, Kick Members, Ban Members, Manage Channels and View Audit Log. The bot's role must be above roles it needs to moderate.

## Configuration

All supported environment variables and their defaults are documented in .env.example. Important settings:

- PREFIX: command prefix (default !). $setup remains reserved for the setup command.
- OWNER_ID: your Discord user ID; keep this private.
- DATA_FILE: JSON data path and SQLite import source (default data/pydis_data.json).
- STORAGE_BACKEND: `json` (default) or `sqlite`.
- SQLITE_FILE: SQLite database path (default data/pydis_data.sqlite3).

To opt into SQLite, stop the bot, set `STORAGE_BACKEND=sqlite`, and start it once. If the database does not yet contain state, the bot imports `DATA_FILE` when it exists. The JSON source is left untouched as a pre-migration copy; it is not updated after SQLite becomes the active source of truth. Do not switch back to JSON expecting it to contain changes made after migration.
- DISABLED_COGS: comma-separated optional cogs to skip at startup.
- APPEAL_URL: optional appeal link shown in moderation DMs.

Do not commit .env, bot tokens, Discord user data, logs or transcripts. If a token is exposed, reset it immediately in the Developer Portal.

## Data safety and backups

The JSON backend writes its file atomically. SQLite uses WAL journaling and transactional snapshot updates. Stop the bot before making a manual backup or restoring a backup; for SQLite, copy the database only while the bot is stopped (or use SQLite’s online backup API). Keep backups outside the public repository and restrict access because the data can contain server configuration, moderation cases, reminders and user IDs.

If the JSON file is invalid, the bot attempts to preserve it as <filename>.corrupt-<timestamp> rather than silently replacing it. Inspect and restore the backup before deleting it. If the original file cannot be moved, the bot refuses to overwrite it on save.

Use one bot process per data file/database. Both backends retain the existing in-memory state-dictionary interface and are intended for one bot process. SQLite transactions protect snapshot commits, but this is not a multi-process application architecture or a row-level ORM.

## Granular staff permissions

By default, existing staff-role behavior is unchanged. A member with Manage Server can configure separate access roles for moderation, modmail, automod and community commands:

```text
!staffperm
!staffperm set moderation @Moderators
!staffperm add moderation @SeniorModerators
!staffperm remove moderation @Moderators
!staffperm reset moderation
```

Using `set` replaces that category's legacy Staff-role fallback. The first use of `add` preserves the existing Staff role and adds the new role. Once configured, only listed roles, server administrators, the server owner and configured bot owners can use that category. An empty configured list denies ordinary staff access, while administrators, the server owner and configured bot owners retain access. Resetting the category restores the original global Staff-role behavior. Configure these permissions carefully to avoid locking staff out.

## Optional starboard

The starboard is disabled until configured by a member with Manage Server:

```text
!starboard set #starboard 3 ⭐
!starboard
!starboard disable
```

The source channels need to be visible to the bot and the bot needs Read Message History there. The destination needs View Channel, Send Messages, Embed Links and Read Message History. Disabling the starboard leaves existing posts in place.

## Troubleshooting

- Bot says no token was found: create .env next to main.py, or set DISCORD_TOKEN in the host's environment panel.
- Prefix commands do not respond: enable Message Content Intent in both the Developer Portal and the bot's code configuration; check PREFIX.
- Member and join events do not work: enable Server Members Intent in the Developer Portal.
- Moderation action fails: check the bot's permission and role position; Discord does not allow bots to moderate members with equal or higher roles.
- Modmail channel cannot be created: check Manage Channels and category permissions; run $setup as the server owner or configured bot owner.
- Anti-nuke cannot identify an actor: grant View Audit Log. Discord audit-log events can be delayed; the bot deliberately avoids attributing an unrelated event when it cannot correlate the target. A newly added bot is removed only when its inviter is verified and lacks both Manage Server and Administrator. If the inviter cannot be verified, the bot alerts the configured owner and takes no automatic removal action.
- A cog fails to load: read the startup log, verify dependencies, and check whether the cog was listed in DISABLED_COGS.

## Privacy and moderation transparency

Message logging, modmail transcripts and moderation cases may contain personal information. Configure their channels as private, limit staff access, set a retention policy appropriate for your community, and tell members what is logged in your server rules or privacy notice. Do not publish private transcripts or credentials.
