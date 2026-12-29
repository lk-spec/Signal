"""Explainable signals with explicit denominators and an actionable topic taxonomy."""

import re
from collections import Counter
from datetime import date, timedelta
from product import plan

TOPICS = {
    "billing": "invoice|receipt|checkout|payment|billing|refund|charge|subscription",
    "search": "search|query|lookup|find|keyword",
    "integrations": "slack|sync|jira|connector|integration|webhook",
    "onboarding": "setup|onboarding|wizard|verification|invite|activation",
    "reporting": "report|dashboard|csv|chart|spreadsheet",
    "performance": "slow|freeze|crash|latency|performance|timeout",
}


def annotate(r):
    text = r["body"].lower()
    topic = next(
        (t for t, pattern in TOPICS.items() if re.search(pattern, text)), "other"
    )
    bad = re.search(
        "slow|fail|cannot|can't|missing|confusing|crash|lost|stuck|freez|error|wrong|twice|broken|never|irrelevant|unable|disappear|unavailable|inaccurate|duplicate|timeout|empty",
        text,
    )
    good = re.search(
        "love|great|excellent|helpful|easy|perfect|faster|smooth|reliable|clear", text
    )
    return {k: r[k] for k in ["id", "body", "source", "segment", "day"]} | dict(
        topic=topic, sentiment="Negative" if bad else "Positive" if good else "Neutral"
    )


def summarize(rows):
    buckets = []
    for topic, n in Counter(x["topic"] for x in rows).most_common():
        group = [x for x in rows if x["topic"] == topic]
        bad = sum(x["sentiment"] == "Negative" for x in group)
        title, metric, proposal = plan(topic)
        buckets.append(
            dict(
                topic=topic,
                title=title,
                count=n,
                negative=bad,
                score=round(100 * (0.45 * n / len(rows) + 0.55 * bad / n)),
                proposal=proposal,
                metric=metric,
            )
        )
    return sorted(buckets, key=lambda b: -b["score"])


def demo():
    scenarios = {
        "billing": [
            "Invoice export failed when I closed the month.",
            "The payment screen stays empty after checkout.",
            "Our finance team cannot download a PDF invoice.",
            "I was charged twice for the same subscription.",
            "The refund amount looks wrong.",
            "Can we send receipts directly to accounting?",
            "The new billing history is easy to read.",
        ],
        "search": [
            "Search returns irrelevant archived documents.",
            "My search filters disappear when I change pages.",
            "Keyword lookup is slow on large folders.",
            "I cannot find a project using its exact ID.",
            "Search is much faster this week.",
            "Could search remember my last filter?",
        ],
        "integrations": [
            "Slack sync stopped with an error.",
            "Jira creates duplicate comments.",
            "The connector failed without warning.",
            "Slack notifications are reliable now.",
            "Could the webhook retry overnight?",
        ],
        "onboarding": [
            "The setup wizard is confusing.",
            "An invite never arrived.",
            "Verification failed on the last screen.",
            "The onboarding checklist was helpful.",
            "The new setup flow is smooth.",
        ],
        "reporting": [
            "The weekly report is missing columns.",
            "The dashboard charts show inaccurate totals.",
            "The scheduled report is helpful.",
            "Could the CSV include project IDs?",
        ],
        "performance": [
            "The mobile app crashes on resume.",
            "Large files freeze the browser.",
            "The app is faster since the update.",
        ],
    }
    data = []
    for week, n in enumerate([12, 15, 13, 19, 17, 22, 25, 29]):
        for i in range(n):
            key = list(scenarios)[(i * 7 + week) % 6] if i >= week else "billing"
            phrase = scenarios[key][(week * 3 + i // 6 + i) % len(scenarios[key])]
            data.append(
                dict(
                    text=phrase,
                    source=["Slack", "Zendesk", "Jira", "Interview"][(i + week) % 4],
                    segment=["Enterprise", "Growth", "Starter"][(i // 2 + week) % 3],
                    day=(
                        date.today() - timedelta(days=55 - week * 7 - i % 7)
                    ).isoformat(),
                )
            )
    return data
