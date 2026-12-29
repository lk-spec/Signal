"""Convert local exports or the first read-only page of connected feedback."""

import csv, io, json, os, re
from datetime import date, datetime, timezone
import httpx


def clean(value, limit):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or "\x00" in value
    ):
        raise ValueError(f"Expected non-empty text up to {limit} characters")
    return value.strip()


def convert(raw, kind):
    if kind == "csv":
        records = list(csv.DictReader(io.StringIO(raw), strict=True))
    else:
        data = json.loads(raw)
        if kind == "jira":
            records = [
                dict(
                    text=r["fields"]["summary"],
                    day=r["fields"]["created"][:10],
                    source="Jira",
                )
                for r in data["issues"]
            ]
        elif kind == "zendesk":
            records = [
                dict(
                    text=r.get("description") or r["subject"],
                    day=r["created_at"][:10],
                    source="Zendesk",
                )
                for r in data["tickets"]
            ]
        elif kind == "slack":
            records = [
                dict(
                    text=r["text"],
                    day=datetime.fromtimestamp(float(r["ts"]), timezone.utc)
                    .date()
                    .isoformat(),
                    source="Slack",
                )
                for r in (data if isinstance(data, list) else data["messages"])
                if r.get("text")
            ]
        else:
            records = data
    if not isinstance(records, list) or not 1 <= len(records) <= 500:
        raise ValueError("Supply 1–500 records")
    result = []
    for r in records:
        d = r.get("day") or r.get("date") or date.today().isoformat()
        result.append(
            dict(
                text=clean(r["text"], 3000),
                source=clean(r.get("source") or "Import", 50),
                segment=clean(r.get("segment") or "Unknown", 50),
                day=date.fromisoformat(d).isoformat(),
            )
        )
    return result


def fetch(kind):
    # Only operator-configured tenants. No client-supplied URLs or credentials.
    env = os.environ
    if kind == "slack":
        resp = httpx.get(
            "https://slack.com/api/conversations.history",
            headers={"Authorization": "Bearer " + env["SLACK_TOKEN"]},
            params={"channel": env["SLACK_CHANNEL"], "limit": 100},
            timeout=15,
        )
    else:
        prefix = kind.upper() + "_"
        tenant = env[prefix + "TENANT"]
        if not re.fullmatch("[a-z0-9-]+", tenant):
            raise ValueError("Invalid tenant")
        email = env[prefix + "EMAIL"]
        if kind == "jira":
            url = f"https://{tenant}.atlassian.net/rest/api/3/search/jql"
            params = {
                "jql": env["JIRA_JQL"],
                "fields": "summary,created",
                "maxResults": 100,
            }
        else:
            email += "/token"
            url = f"https://{tenant}.zendesk.com/api/v2/tickets.json"
            params = {"per_page": 100}
        resp = httpx.get(
            url, auth=(email, env[prefix + "TOKEN"]), params=params, timeout=15
        )
    resp.raise_for_status()
    return convert(resp.text, kind)
