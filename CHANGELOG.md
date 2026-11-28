# Changelog

## Reliability and safety improvements (unreleased)
- Anti-nuke now correlates audit-log entries to the exact affected target, retries briefly for Discord audit-log delay, and avoids counting the same entry twice during concurrent events.
- Anti-nuke reports failed enforcement instead of claiming a ban or bot removal succeeded.
- Modmail thread ownership is stored by channel ID; legacy topic-based threads are migrated when found.
- Moderation DMs are sent only after Discord confirms a kick or ban.
- JSON storage uses unique temporary files, flushes data before atomic replacement, validates known collection shapes, and preserves unreadable data files rather than silently overwriting them.
- Added regression tests for audit-log matching, modmail mapping, moderation action ordering, and storage recovery.

## 7.0
- Automod: leaked-secret removal, phishing/scam detection, blocked words, emoji/caps/formatting rules, duplicate detection, strikes with automatic escalation, edited-message re-checks.
- Join-raid protection (`!raidmode`).
- Owner-only `$setup` (optional Auto-create button); owner and token come from `.env`.
- Removed hardcoded owner ID and invite; added tests, CI, MIT license.
