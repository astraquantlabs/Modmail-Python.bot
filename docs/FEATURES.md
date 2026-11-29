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

## Advanced programming toolkit\n\nThe advanced toolkit adds bounded project ZIP inspection, AST-based Python review, README draft generation, requirements and TOML dependency inspection, conservative regex validation, JSON formatting, optional safe YAML formatting, Python quizzes, and read-only GitHub repository/issue/PR lookups. These tools do not execute submitted source or require paid AI services. GitHub lookups use fixed public API endpoints; an optional read-only GITHUB_TOKEN can raise API rate limits. See [Advanced programming toolkit](ADVANCED_PROGRAMMING.md) for commands, limits and safety boundaries.\n\n## Optional sandboxed execution service

The repository includes a separately deployed runner for Python, JavaScript, C, C++ and Java. It is not required for normal bot operation. The runner accepts authenticated, bounded requests and launches a disposable network-disabled container for each execution. The Discord bot itself never runs submitted source. See the [self-hosted runner guide](../runner/README.md) for host requirements and deployment.

When a provider is configured and a server manager enables the feature:

- `/run` or `!run` submits explicit source code, one supported source attachment, and optional standard input.
- `/runner enable` or `!runner enable true` enables execution for that server; it is disabled by default.
- `/runner access` or `!runner access staff|roles|everyone` selects who may execute code. Role mode uses explicit Discord role IDs.
- `/runner role` or `!runner role @Role true|false` adds or removes an allowed role.
- `/runner languages` or `!runner languages python,javascript,c,cpp,java` selects the server's enabled language subset.
- `/runner codeblocks` or `!runner codeblocks true|false` opts into or disables automatic submission of one complete fenced code block per message.
- `/runner limits` or `!runner limits 10 50` sets the per-user cooldown in seconds and the rolling hourly guild quota (cooldown 5–60 seconds; quota 1–100).

Access defaults to staff and code-block auto-submission defaults to off. The bot fails closed if the provider is missing. Per-user cooldown and per-guild quota counters are process-local and reset on bot restart; they are not distributed rate limits. Global execution resource ceilings are enforced by the runner and cannot be raised by server settings.

When a provider is configured and a server manager enables the feature:

- `/run` or `!run` submits explicit source code, one supported source attachment, and optional standard input.
- `/runner enable true` enables execution for that server; it is disabled by default.
- `/runner access staff|roles|everyone` selects who may execute code. Role mode uses explicit Discord role IDs.
- `/runner role @Role true|false` adds or removes an allowed role.
- `/runner languages python,javascript,c,cpp,java` selects the server's enabled language subset.
- `/runner codeblocks true|false` opts into or disables automatic submission of one complete fenced code block per message.
- `/runner limits 10 50` sets the per-user cooldown in seconds and the rolling hourly guild quota (cooldown 5–60 seconds; quota 1–100).

Access defaults to staff and code-block auto-submission defaults to off. The bot fails closed if the provider is missing. Per-user cooldown and per-guild quota counters are process-local and reset on bot restart; they are not distributed rate limits. Global execution resource ceilings are enforced by the runner and cannot be raised by server settings.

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
