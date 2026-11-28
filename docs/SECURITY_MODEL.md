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
