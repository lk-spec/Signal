import json, os, secrets
from fastapi.testclient import TestClient
import pytest
from server.api import app
from server.ingest import convert
from server.generation import generate
from server.search import encode
from server.discovery import discover


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNAL_FILE", str(tmp_path / "test.db"))
    if not os.getenv("TEST_POSTGRES"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(app) as c:
        yield c


def register(c):
    auth = {"login": "u" + secrets.token_hex(5), "password": "test-only-long"}
    assert c.post("/api/account/register", json=auth).status_code == 200
    wid = c.get("/api/spaces").json()["spaces"][0]["id"]
    return f"/api/w/{wid}", auth


def test_access(client):
    c = client
    assert c.get("/api/spaces").status_code == 401
    path, auth = register(c)
    assert c.post("/api/spaces", json={"name": "Second"}).status_code == 200
    assert c.post("/api/logout", json={}).status_code == 200
    assert c.get(path).status_code == 401
    register(c)
    assert c.get(path).status_code == 404
    assert c.post(path + "/import", json={"kind": "demo"}).status_code == 404
    assert c.post("/api/account/login", json=auth).status_code == 200
    assert c.get(path).status_code == 200
    assert (
        c.post("/api/logout", headers={"Origin": "https://example.org"}).status_code
        == 403
    )


def test_studio(client):
    c = client
    p, _ = register(c)
    assert c.post(p + "/import", json={"kind": "demo"}).json()["added"] == 152
    rows = c.get(p).json()["reports"]
    assert len(rows) == 152
    clusters = c.get(p + "/clusters").json()
    assert sorted(i for group in clusters for i in group["ids"]) == sorted(
        r["id"] for r in rows
    )
    hits = c.post(p + "/search", json={"q": "Why are receipts unavailable?"}).json()[
        "hits"
    ]
    assert hits and len({r["body"] for r in hits}) == len(hits)
    assert any("invoice" in r["body"].lower() for r in hits)
    assert (
        c.post(p + "/decisions", json={"title": "Fix", "ids": [-1]}).status_code == 422
    )
    payload = {"title": "Fix", "ids": [hits[0]["id"]]}
    d = c.post(p + "/decisions", json=payload).json()["id"]
    assert c.post(p + "/decisions", json=payload).status_code == 409
    url = p + "/decisions/" + str(d)
    edit = {"revision": 1, "stage": "Shipped", "body": "new text"}
    assert c.put(url, json=edit).status_code == 200
    assert c.put(url, json=edit).status_code == 409
    assert [r["revision"] for r in c.get(url).json()] == [2, 1]
    other = c.post("/api/spaces", json={"name": "Separate"}).json()["id"]
    assert c.get(f"/api/w/{other}/decisions/{d}").json() == []
    assert c.post(f"/api/w/{other}/decisions", json=payload).status_code == 422


def test_validation(client):
    p, _ = register(client)
    assert (
        client.post(
            p + "/import", json={"kind": "json", "raw": '[{"text":"ok"},{}]'}
        ).status_code
        == 422
    )
    assert not client.get(p).json()["reports"]
    assert (
        client.post(p + "/import", json={"kind": "slack", "live": True}).status_code
        == 403
    )
    for n in (1, 0):
        assert (
            client.post(
                p + "/import", json={"kind": "csv", "raw": "text,day\nHello,2026-07-09"}
            ).json()["added"]
            == n
        )


@pytest.mark.parametrize(
    "kind,data",
    [
        ("slack", [{"text": "problem", "ts": "1710000000.000"}]),
        ("zendesk", {"tickets": [{"subject": "problem", "created_at": "2025-04-01"}]}),
        (
            "jira",
            {"issues": [{"fields": {"summary": "problem", "created": "2026-01-01"}}]},
        ),
    ],
)
def test_connector(kind, data):
    assert convert(json.dumps(data), kind)[0]["text"] == "problem"


@pytest.mark.parametrize(
    "id,quote,ok",
    [(4, "Save failed", True), (4, "Wrong quote", False), (6, "Save failed", False)],
)
def test_quote(monkeypatch, id, quote, ok):
    class Fake:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "response": json.dumps(
                    {"claims": [{"text": "failure", "id": id, "quote": quote}]}
                )
            }

    monkeypatch.setattr("httpx.post", lambda *a, **k: Fake())
    assert bool(generate("summary", [{"id": 4, "body": "Save failed again"}])) == ok


def test_neural():
    v = encode(
        ["Unable to pay by card", "Checkout payment error", "My dog needs walking"]
    )
    assert v.shape == (3, 384) and v[0] @ v[1] > v[0] @ v[2]


def test_duplicate_evidence(client):
    path, _ = register(client)
    payload = [
        {"text": "Invoice export failed", "source": s} for s in ("support", "review")
    ]
    assert (
        client.post(
            path + "/import", json={"kind": "json", "raw": json.dumps(payload)}
        ).json()["added"]
        == 2
    )
    hits = client.post(path + "/search", json={"q": "Invoice export"}).json()["hits"]
    assert len(hits) == 1 and hits[0]["mentions"] == 2


def test_long_report(client):
    p, _ = register(client)
    text = "A" * 2990
    assert (
        client.post(p + "/import", json={"kind": "csv", "raw": "text\n" + text}).json()[
            "added"
        ]
        == 1
    )


def test_export_legacy(tmp_path):
    import sqlite3
    from export_v05 import export

    db = tmp_path / "old.db"
    with sqlite3.connect(db) as c:
        c.execute(
            "CREATE TABLE feedback(id INTEGER PRIMARY KEY, text TEXT, source TEXT)"
        )
        c.execute("INSERT INTO feedback VALUES(1,'Example','CSV')")
    export(db, tmp_path / "new")
    assert json.loads((tmp_path / "new/batch-1.json").read_text()) == [
        {"text": "Example", "source": "CSV"}
    ]
