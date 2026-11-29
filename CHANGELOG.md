# Changelog

## Staging verification guidance (unreleased)
- Added a repeatable private-server checklist for startup, storage, programming commands, moderation, Modmail, the optional runner and controlled load testing.
- Documented automated CI commands and explicit limits on capacity claims and staging safety.

## Programming toolkit validation fixes (unreleased)
- Static Python review now rejects invalid UTF-8 source and handles parser/visitor recursion failures without crashing the command.
- Python syntax validation and static review now check compilation scope without executing submitted source.
- JSON formatting rejects non-standard constants and numeric overflow, and safely serializes escaped surrogates while preserving valid Unicode.

## Self-hosting documentation and compatibility (unreleased)
- Added the optional read-only `GITHUB_TOKEN` to the sample environment file and setup reference.
- Added the conditional `tomli` dependency so Python 3.10 can inspect `pyproject.toml` manifests.
- Corrected literal escaped line breaks in the README, feature guide and sample environment file; removed duplicated runner instructions from the feature guide.

## Documentation refresh (unreleased)
- Reframed the project documentation around Programming Bot as a programming-community Discord bot.
- Replaced the oversized README with a concise project overview, feature summary, quick start, architecture map and documentation index.
- Added a dedicated setup and deployment guide and a high-level project history.
- Clarified current single-process and file-backed storage limitations; no unverified scale claims are made.

## Storage, staff access and engineering quality (unreleased)
- Added an optional standard-library SQLite backend with WAL journaling and transactional snapshot writes; JSON remains the default.
- Added first-start import from the existing JSON file, including legacy single-file settings, without modifying or deleting the source JSON.
- Added safeguards and tests for malformed SQLite payloads, invalid persisted settings, guild-default isolation and concurrent initialization.
- Added category-specific staff role permissions for moderation, modmail, automod and community commands, with legacy Staff-role fallback, manager configuration commands, and administrator/server-owner bypass.
- Expanded CI to Python 3.10–3.14.

## Reliability, safety and community improvements (unreleased)
- Added opt-in self-assignable roles for language, project and notification groups, with an explicit allowlist and role-hierarchy/integration checks.
- Added a Community cog with reaction polls (2–5 validated choices) and a per-server suggestion inbox with manager-only configuration; both prefix and slash entry points are supported where appropriate.
- Added pure validation helpers and regression tests for poll parsing and suggestion length/normalization.

## Reliability and safety improvements (unreleased)
- Anti-nuke now correlates audit-log entries to the exact affected target, retries briefly for Discord audit-log delay, and avoids counting the same entry twice during concurrent events.
- Anti-nuke reports failed enforcement instead of claiming a ban or bot removal succeeded.
- Modmail thread ownership is stored by channel ID; legacy topic-based threads are migrated when found.
- Moderation DMs are sent only after Discord confirms a kick or ban.
- JSON storage uses unique temporary files, flushes data before atomic replacement, validates known collection shapes, and preserves unreadable data files rather than silently overwriting them.
- Added regression tests for audit-log matching, modmail mapping, moderation action ordering, storage recovery and legacy-data migration.
- Added an optional per-server starboard with configurable channel, reaction and threshold; posts are updated in place and tracked across restarts.
- Moved anti-nuke audit-log retries outside the shared lock and added per-actor enforcement guards so one guild cannot block another.
- Batched legacy Modmail mapping saves and added storage-failure recovery without abandoning a created support channel.
- Expanded CI coverage to Python 3.10–3.14 and added contributor, operations and issue-reporting guidance.

## 7.0
- Automod: leaked-secret removal, phishing/scam detection, blocked words, emoji/caps/formatting rules, duplicate detection, strikes with automatic escalation, edited-message re-checks.
- Join-raid protection (`!raidmode`).
- Owner-only `$setup` (optional Auto-create button); owner and token come from `.env`.
- Removed hardcoded owner ID and invite; added tests, CI, MIT license.

## Unreleased
- Prevent anti-nuke from removing bots invited by verified server managers.
- Fail safely and notify the configured owner when an inviter cannot be verified.
- Add security-model and feature documentation for self-hosters.
