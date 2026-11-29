# Project history

Programming Bot is a modular, self-hosted Discord bot focused on programming and developer communities.

## Project direction

The project combines developer-facing utilities with the community infrastructure needed to run an active programming server. Its design emphasizes:

- **Modularity:** features are separated into Discord cogs under `bot/cogs/`.
- **Shared services:** common policy and business logic live under `bot/services/`.
- **Self-hosting:** the bot runs as a Python process and does not require a paid hosted control plane.
- **Data continuity:** the existing JSON state format remains supported, with an optional SQLite backend.
- **Safety:** moderation and security actions should respect Discord permissions, role hierarchy and verified audit-log attribution.

## Major capability areas

- Programming resources and developer lookup commands.
- Moderation, case history and staff permission controls.
- Automod, anti-nuke detection and join-raid protection.
- Modmail and member support workflows.
- Community features such as polls, suggestions, reminders, tags, welcome messages, giveaways and self-assignable roles.

See [FEATURES.md](FEATURES.md) for the current feature overview and [CHANGELOG.md](../CHANGELOG.md) for recorded changes.

## Architecture decisions

### Cog-based feature modules

The bot loads Python extensions from `bot/cogs/` at startup. A feature can be organized as its own cog instead of adding more event and command logic to the main entry point.

### Shared services for reusable logic

Reusable operations and deterministic policy checks belong in `bot/services/`. This makes behavior easier to test and reduces duplicated permission, storage and moderation logic.

### Backward-compatible persistence

JSON remains the default storage backend for existing deployments. SQLite is optional and imports the existing JSON state on first use when the target database has not yet been initialized. The current state-dictionary storage interface is intentionally retained for compatibility.

### Safe attribution before enforcement

Anti-nuke detection uses audit-log correlation against the affected target. When the actor cannot be verified, the bot should log or alert rather than punish an unrelated member.

## Scale limitations

The current architecture is a single-process bot using file-backed state. It should not be described as horizontally scalable or as proven for a specific member count without measurements. Very large deployments need separate evaluation of Discord sharding, event throughput, storage contention, memory use, rate limits, monitoring and recovery procedures.
