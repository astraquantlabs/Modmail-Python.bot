"""Read-only moderation analytics built from the existing case ledger."""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping


def summarize_cases(cases: Iterable[Mapping], *, guild_id: int, since: int) -> dict:
    """Summarize valid cases for one guild since a Unix timestamp.

    The function never mutates stored cases and ignores malformed legacy rows.
    """
    selected = []
    for case in cases:
        if not isinstance(case, Mapping):
            continue
        try:
            if int(case.get("guild", 0)) != guild_id or int(case.get("at", 0)) < since:
                continue
            action = case.get("action")
            moderator = int(case.get("mod", 0))
            target = int(case.get("user", 0))
            timestamp = int(case.get("at", 0))
            if not isinstance(action, str) or not action.strip() or moderator <= 0 or target <= 0:
                continue
            selected.append((action.strip(), moderator, target, timestamp, str(case.get("reason", ""))))
        except (TypeError, ValueError, OverflowError):
            continue

    actions = Counter()
    moderators = Counter()
    targets = set()
    automated = 0
    for action, moderator, target, _timestamp, reason in selected:
        normalized = action.split(maxsplit=1)[0].lower()
        if normalized.startswith("automod:"):
            normalized = "automod"
        actions[normalized] += 1
        moderators[moderator] += 1
        targets.add(target)
        if action.lower().startswith("automod:") or reason.lower().startswith("automod:"):
            automated += 1

    return {
        "total": len(selected),
        "actions": dict(sorted(actions.items())),
        "top_moderators": sorted(moderators.items(), key=lambda item: (-item[1], item[0]))[:5],
        "unique_targets": len(targets),
        "automated": automated,
    }
