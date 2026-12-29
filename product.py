"""Product hypotheses and a structured draft derived from saved evidence."""

from collections import Counter

PLAYBOOK = {
    "onboarding": (
        "Reduce setup drop-off",
        "first-session activation rate",
        "Guide users through the first incomplete step and preserve progress.",
    ),
    "search": (
        "Improve search relevance",
        "successful searches per session",
        "Show active constraints and let users recover from empty results.",
    ),
    "billing": (
        "Make billing self-service reliable",
        "billing tasks completed without support",
        "Show transaction state, actionable errors and a safe recovery path.",
    ),
    "integrations": (
        "Make sync failures actionable",
        "successful sync rate",
        "Display last sync, failure reason and an explicit retry control.",
    ),
    "performance": (
        "Reduce time lost to slow workflows",
        "p95 task duration",
        "Instrument slow operations and preserve work when requests time out.",
    ),
    "reporting": (
        "Make reports easier to reproduce",
        "successful report runs",
        "Persist filter settings and show when the report was last refreshed.",
    ),
}


def plan(topic):
    return PLAYBOOK.get(
        topic.lower(),
        (
            f"Investigate {topic}",
            "task completion rate",
            "Prototype a fix for the most frequent verified failure.",
        ),
    )


def draft(title, status, rows):
    if not rows:
        raise ValueError("No evidence available")
    sources = Counter(r[2] for r in rows)
    _, metric, proposal = next(
        (p for p in PLAYBOOK.values() if p[0] == title), plan("feedback")
    )
    return "\n".join(
        [
            f"# {title}",
            f"Status: {status}",
            "Draft for product review",
            "",
            "## Problem evidence",
            f"{len(rows)} records. "
            + ", ".join(f"{k} ({n})" for k, n in sources.items()),
            *[f"[{i}] {src} — {text}" for i, text, src in rows],
            "",
            "## Proposed scope",
            proposal,
            "Out of scope — changes unrelated to the reproduced issue.",
            "",
            "## Acceptance criteria",
            "1. Reproduce a cited case and verify the primary task completes after the change.",
            "2. Simulate failure. The user can recover without losing progress or creating duplicates.",
            "3. Log outcomes without collecting raw feedback or sensitive fields.",
            "",
            "## Measurement and rollout",
            f"Primary metric — {metric}. Measure a baseline before setting the target.",
            "Pilot with affected users. Monitor support requests and errors. Roll back on regression.",
            "",
            "## Open questions",
            "Which reports share one cause? Who owns the pilot? What target would justify rollout?",
        ]
    )
