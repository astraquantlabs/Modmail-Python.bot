# Programming Bot feature guide

Programming Bot is a modular Discord bot for programming and developer communities. Features are organized as cogs under `bot/cogs/` and shared services under `bot/services/`.

## Programming and developer utilities

- Python syntax validation without execution (`codecheck`).
- Optional Black-backed formatting (`formatcode`); install Black separately to enable it.
- Curated Python error explanations (`explainerror`) and reusable snippets (`snippet`, `snippets`).
- Python package and documentation lookup tools.
- PEP and language documentation references.
- Stack Overflow lookup utilities.
- Character and Discord snowflake information.
- Reusable programming tags and a dynamically generated help menu.

## Optional sandboxed execution service

The repository includes a separately deployed runner for Python, JavaScript, C, C++ and Java. It is not required for normal bot operation. The runner accepts authenticated, bounded requests and launches a disposable network-disabled container for each execution. The Discord bot itself never runs submitted source. See the [self-hosted runner guide](../runner/README.md) for host requirements and deployment.

## Community tools

- **Polls:** reaction-based polls with validated choices.
- **Suggestions:** per-server suggestion inbox configured by managers.
- **Self-assignable roles:** opt-in roles from an explicit allowlist, with hierarchy and managed-role checks.
- **AFK:** status tracking and automatic notices.
- **Reminders:** persistent reminders.
- **Tags:** reusable server-specific text and programming help resources.
- **Welcome messages:** configurable welcome messages and optional DMs.
- **Giveaways:** start, end and reroll workflows with a persistent join button.
- **Subscriptions:** subscription-related community commands.

## Moderation and safety

- **Moderation:** warnings, timeouts, kicks, bans, jail/unjail, channel tools and case history through shared moderation logic.
- **Staff permissions:** separate role allowlists for moderation, Modmail, automod and community tools.
- **Automod:** configurable checks for spam, mentions, links, attachments, phishing, exposed secrets, blocked words, formatting, duplicates and other disruptive content.
- **Anti-nuke:** destructive-action detection correlated to Discord audit-log targets.
- **Raid guard:** join-burst detection and temporary raid mode with account-age screening.
- **Message logs:** deleted, edited and bulk-deleted message events, plus member join/leave events.
- **Modmail:** private member-to-staff threads, staff replies, anonymous replies, transcripts and blocking controls.

## Setup and commands

- `$setup` opens the server setup panel.
- `!help` or `/help` displays the commands currently loaded by the bot.
- Prefix commands use `!` by default; slash commands are available where implemented.
- Staff, manager and owner commands require the relevant Discord permissions or configured role access.

Command availability can depend on loaded cogs, server configuration, Discord permissions and role hierarchy. Use the live help menu for exact syntax.

## Optional features and configuration

- The starboard is inactive until configured by a server administrator.
- Optional cogs can be skipped with the `DISABLED_COGS` environment variable.
- JSON is the default storage backend. SQLite can be selected with `STORAGE_BACKEND=sqlite`.

See [SETUP.md](SETUP.md) to install and configure the bot, and [OPERATIONS.md](OPERATIONS.md) for storage and deployment details.
