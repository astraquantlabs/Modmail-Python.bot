# Moderation intelligence

## Moderation analytics

Staff with the configured moderation permission can run:

- `!modstats` — summarize the last 7 days.
- `!modstats 30` — summarize the last 30 days.

The reporting window accepts 1–90 days. Reports use the existing moderation case ledger and are scoped to the current server. They show total cases, unique users actioned, automated cases, action categories, and the five most active moderator IDs.

Analytics are read-only. They do not infer message volume, determine guilt, or recommend punishments. Automated counts include cases explicitly labelled by AutoMod or cases whose reason begins with `Automod:`. Historical malformed case rows are ignored rather than crashing the report.

## False-positive handling

Automod and raid protection are separate from analytics. Staff should review the case reason and relevant mod-log context before escalating a disputed event. Keep trusted staff and role exemptions current, review custom blocked words and link allow-lists, and use the existing per-guild strike policy to tune repeat-offender escalation. Avoid granting broad exemptions as a substitute for fixing an over-aggressive rule.

## Operational limits

The current case ledger is stored as one collection in the configured JSON or SQLite backend. Analytics scan that collection in memory, so reports are intended for normal community operations rather than high-volume BI workloads. The report does not export member data or send it to an external service.
