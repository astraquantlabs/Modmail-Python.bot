# Programming Bot

**A modular Discord bot built for programming and developer communities.**

Programming Bot brings developer utilities, community tools, moderation, automod, raid protection, and member support into one self-hosted Python project. Its cog-based architecture keeps features separated so contributors can maintain and extend the bot without turning the project into one giant file.

[![CI](https://github.com/astraquantlabs/Modmail-Python.bot/actions/workflows/ci.yml/badge.svg)](https://github.com/astraquantlabs/Modmail-Python.bot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

> The project is open source. You can self-host it, study it, modify it, and use it in your own community under the MIT License. See [LICENSE](LICENSE).

## What it does

### Developer and programming tools
- Python syntax validation, optional Black formatting, error explanations and reusable code snippets.
- Python package and documentation lookup utilities.
- Advanced project analysis, AST-based code review, README draft generation and dependency manifest inspection.
- Bounded regex validation, JSON/YAML formatting, programming quizzes and read-only GitHub lookups.
- PEP, language documentation, Stack Overflow and character information helpers.
- Existing Python utilities remain available; the formatter is optional and can be installed with `python -m pip install black`.
- Reusable programming tags and help resources.
- Optional self-hosted Python, JavaScript, C, C++ and Java execution through a separate isolated runner. The bot never executes submitted code itself; see the [runner deployment guide](runner/README.md).
- A command-driven help menu generated from loaded commands.

### Community management
- Polls and a configurable suggestion inbox.
- Self-assignable roles with an explicit allowlist and role-hierarchy checks.
- AFK status, reminders, tags, welcome messages and giveaways.
- Configurable staff permissions for moderation, modmail, automod and community tools.

### Safety and moderation
- Moderation commands with role-hierarchy checks and case history.
- Configurable automod for spam, mentions, links, phishing, exposed credentials, attachments and other disruptive content.
- Anti-nuke detection based on audit-log correlation.
- Join-raid protection and security event history.
- Modmail threads for private member-to-staff support.

Feature details and command examples: [Feature guide](docs/FEATURES.md).

## Quick start

**Requirements:** Python 3.10 or newer, a Discord application/bot token, and a host that can keep a Python process running with persistent storage.

1. Create a bot application in the [Discord Developer Portal](https://discord.com/developers/applications).
2. Enable **Server Members Intent** and **Message Content Intent** under the bot's privileged gateway intents.
3. Clone the repository and install its dependencies:

```bash
git clone https://github.com/astraquantlabs/Modmail-Python.bot.git
cd Modmail-Python.bot
python -m pip install -r requirements.txt
```

4. Copy `.env.example` to `.env`, then set `DISCORD_TOKEN` and your Discord user ID in `OWNER_ID`.
5. Start the bot:

```bash
python main.py
```

6. Invite it with only the permissions required by the features you intend to use. In your server, run `$setup` to configure staff, modmail and log channels.

The full installation, invitation, configuration, hosting and troubleshooting steps are in [Setup and deployment](docs/SETUP.md).

## Configuration and data

- The default command prefix is `!`; slash commands are available for supported commands.
- `$setup` is reserved for the setup panel.
- JSON is the default storage backend for compatibility. An optional standard-library SQLite backend is available with `STORAGE_BACKEND=sqlite`.
- Keep the configured data directory persistent across restarts.
- Never commit `.env`, bot tokens, database files, logs, transcripts or backups.

See [.env.example](.env.example) for every supported environment variable and [Operations](docs/OPERATIONS.md) for backups, privacy and troubleshooting.

## Architecture

- `main.py` — application entry point.
- `bot/core.py` — Discord bot lifecycle, extension loading and shared helpers.
- `bot/config.py` — environment settings and tunable policy values.
- `bot/cogs/` — feature modules, loaded automatically at startup.
- `bot/services/` — shared business logic and policy services.
- `runner/` — optional, separately deployed container-isolated execution API and language images.
- `bot/store.py` and `bot/sqlite_store.py` — JSON and optional SQLite persistence.
- `tests/` — automated regression and unit tests.

New Discord features should generally be implemented as a cog in `bot/cogs/`. Put deterministic logic in `bot/services/` where practical and add tests for new behavior.

## Development

```bash
python -m pip install -r requirements-dev.txt
python -m compileall -q bot runner main.py
python -m pyflakes bot runner main.py
python -m pytest -q
```

Read [Contributing](CONTRIBUTING.md) before opening a pull request. CI runs the project's compile, lint and test checks across its configured Python versions.

## Project documentation

| Document | Purpose |
|---|---|
| [Setup and deployment](docs/SETUP.md) | Create the bot, install, configure, invite and host it |
| [Cloudflare Pages deployment](dashboard/DEPLOY_CLOUDFLARE_PAGES.md) | Deploy the dashboard frontend and connect its self-hosted API |
| [Feature guide](docs/FEATURES.md) | Overview of programming, community and moderation features |
| [Advanced programming](docs/ADVANCED_PROGRAMMING.md) | Project analysis, static review, formatters, GitHub tools and quizzes |
| [Operations](docs/OPERATIONS.md) | Storage, backups, permissions, privacy and troubleshooting |
| [Verification and staging tests](docs/TESTING.md) | Automated checks, Discord staging, runner and load-test checklist |
| [Security model](docs/SECURITY_MODEL.md) | Security boundaries and anti-nuke behavior |
| [Project history](docs/HISTORY.md) | High-level project evolution and design decisions |
| [Changelog](CHANGELOG.md) | Version and unreleased change notes |
| [Contributing](CONTRIBUTING.md) | Development workflow and contribution expectations |
| [Security policy](SECURITY.md) | Vulnerability reporting guidance |

## Scale and deployment expectations

Programming Bot is designed as a modular, self-hosted Discord application. It currently uses a single-process bot and a file-backed state store. That is not the same as a horizontally scaled, multi-process service, and the repository does not claim verified operation at a particular member count.

For very large deployments, shard planning, persistent storage strategy, Discord rate-limit behavior, monitoring, and load testing must be evaluated against the actual number of guilds, event volume and enabled features. See [Operations](docs/OPERATIONS.md).

## License

Programming Bot is released under the [MIT License](LICENSE).


## Optional dashboard

An opt-in React + FastAPI dashboard is under active phased development in `dashboard/`. It uses each installation's own Discord OAuth2 application and keeps the bot token separate from dashboard authentication. The dashboard is disabled by default. For the shared Cloudflare Pages deployment, the operator must also host one central FastAPI control-plane API on a Python host that provides a public HTTPS endpoint, persistent storage, and WebSocket support; Cloudflare Pages hosts only the frontend and HTTP proxy. Each bot installation connects outbound to that same API. The API can run on a supported hosting panel or VPS, but a basic Discord-bot-only plan may not expose the public web port or WebSocket routing the API needs. See [Dashboard deployment guide](dashboard/DEPLOY_CLOUDFLARE_PAGES.md) for generic hosting-panel requirements and the HeavenCloud/Pterodactyl checklist. The dashboard remains under phased development and must not be treated as a production admin panel until the remaining checks and security review are complete.
