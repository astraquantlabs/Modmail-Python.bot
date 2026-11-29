# Feature guide

The bot keeps its existing prefix/slash command conventions and loads cogs from `bot/cogs/`. Features that are optional remain disabled or inactive until configured.

## Core features

- **Moderation:** shared moderation service, role-hierarchy checks, case history, warnings, timeouts, kick/ban, unban, jail/unjail and channel tools.
- **Modmail:** private staff threads from member DMs, staff replies, anonymous replies, transcripts, blocking and legacy-thread migration.
- **Automod:** configurable link, spam, mention, attachment, phishing, credential-leak, formatting, duplicate, caps, emoji and raid checks.
- **Anti-nuke and raid guard:** audit-log-correlated destructive-action detection and join-flood protection.
- **Community tools:** AFK, reminders, tags, welcome messages, giveaways, subscriptions and Python/developer lookup commands.
- **Starboard (optional):** reaction-based message highlights. Configure it with `!starboard set #channel 3 ⭐`; disable it with `!starboard disable`.
- **Polls:** create reaction polls with 2–5 unique options using `!poll question | option 1 | option 2` or `/poll`.
- **Suggestion inbox:** members submit ideas with `!suggest` or `/suggest`; managers configure the destination with `!suggestions set #channel`.
- **Self-assignable roles:** managers allowlist roles with `!selfroles add @role`; members opt in/out with `!iam @role` and `!iamnot @role`. Role hierarchy and integration-managed roles are checked.
- **Granular staff permissions:** managers can configure separate role allowlists for moderation, modmail, automod and community commands using `!staffperm`, `!staffperm set`, `!staffperm add`, `!staffperm remove` and `!staffperm reset`. Unconfigured categories preserve the existing Staff-role behavior; server owners and administrators always retain access.

## Programming toolkit

- `!codecheck python <source>` checks Python syntax with the standard-library AST parser; `!codecheck json <source>` validates strict JSON. Submitted code is never executed.
- `!jsonfmt <source>` formats valid JSON and sends large results as an attachment.\n- `!pyoutline <source>` lists top-level Python imports, classes and functions using the AST parser; it does not execute the source.
- `!langdocs <language>` links to official documentation for Python, JavaScript, TypeScript, HTML, CSS, SQL, Java, C, C++, Rust and Go.
- `!pypi <package>` and `!npm <package>` look up package metadata from the official PyPI and npm registries.
- `!snippet save <name> <language> <source>`, `!snippet <name>`, `!snippet list` and `!snippet delete <name>` manage reusable, guild-scoped code snippets.
- Snippets are limited to 50 per server, 10 per member and 4,000 characters each. Members can update/delete their own snippets; Manage Messages can moderate any snippet. Snippets are stored as text and are never executed.
- Syntax checks are bounded to 10,000 source characters and JSON nesting to 100 levels. No paid API or new runtime dependency is required.

## Compatibility and deployment

- Python package layout and existing cogs are retained.
- JSON remains the default storage backend; no database server is required. An optional SQLite backend uses the Python standard library, WAL journaling and transactional snapshot writes. Set STORAGE_BACKEND=sqlite to enable it; first startup imports DATA_FILE without deleting or changing the original JSON file. Both backends currently target one bot process and preserve the existing state-dictionary API.
- Existing legacy settings and Modmail channel-topic metadata remain readable.
- Optional cogs can be skipped with `DISABLED_COGS`.
- The bot is intended to run as one process against one persistent data file.

See [OPERATIONS.md](OPERATIONS.md) for deployment, permissions, backups, privacy and troubleshooting.
