from hashlib import sha256
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import csv, json, os, secrets, time
from pathlib import Path
from typing import Literal
import numpy as np
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import httpx
from pydantic import BaseModel, Field
from product import draft
from .db import database, initialize, postgres
from .search import rank, encode
from .ingest import convert, fetch
from .insights import annotate, summarize, demo
from .generation import generate
from .discovery import discover

ROOT = Path(__file__).resolve().parents[1]
ph = PasswordHasher()


@asynccontextmanager
async def life(app):
    initialize()
    yield


app = FastAPI(title="Signal Studio", version="1.0", lifespan=life)


@app.middleware("http")
async def local_boundary(request: Request, call_next):
    if request.method != "GET":
        if request.headers.get("origin") not in (
            None,
            str(request.base_url).rstrip("/"),
        ):
            return JSONResponse({"detail": "Invalid origin"}, 403)
        if int(request.headers.get("content-length", "0")) > 3000000:
            return JSONResponse({"detail": "Upload too large"}, 413)
    res = await call_next(request)
    if request.url.path.startswith("/api"):
        res.headers["Cache-Control"] = "no-store"
    return res


class Account(BaseModel):
    login: str = Field(pattern=r"^[A-Za-z0-9_-]{3,40}$")
    password: str = Field(min_length=10, max_length=128)


class Space(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"\S")


class Import(BaseModel):
    kind: Literal["demo", "csv", "json", "slack", "jira", "zendesk"]
    raw: str = Field(default="", max_length=2000000)
    live: bool = False


class Ask(BaseModel):
    q: str = Field(min_length=1, max_length=500, pattern=r"\S")
    mode: Literal["keyword", "neural", "hybrid"] = "neural"
    generate: bool = False


class Decision(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    ids: list[int] = Field(min_length=1, max_length=500)
    generate: bool = False


class Revision(BaseModel):
    revision: int = Field(ge=1)
    body: str = Field(min_length=1, max_length=2000000)
    stage: Literal["Planned", "In progress", "Shipped"]


def current(request: Request):
    with database() as s:
        row = s.one(
            "SELECT login FROM sessions WHERE token=? AND expiry>?",
            request.cookies.get("sid", ""),
            int(time.time()),
        )
        if not row:
            raise HTTPException(401, "Sign in first")
        return row["login"]


def access(wid: int, user: str = Depends(current)):
    with database() as s:
        if not s.one("SELECT id FROM spaces WHERE id=? AND owner=?", wid, user):
            raise HTTPException(404, "Unknown workspace")
    return user


@app.post("/api/account/{action}")
def account(action: Literal["register", "login"], data: Account, response: Response):
    login = data.login.lower()
    with database() as s:
        if action == "register":
            if not s.execute(
                "INSERT INTO accounts VALUES (?,?) ON CONFLICT DO NOTHING",
                login,
                ph.hash(data.password),
            ).rowcount:
                raise HTTPException(409, "Username unavailable")
            s.execute(
                "INSERT INTO spaces(owner,name) VALUES(?,?)", login, "Product team"
            )
        else:
            row = s.one("SELECT password FROM accounts WHERE login=?", login)
            try:
                if not row or not ph.verify(row["password"], data.password):
                    raise HTTPException(401, "Invalid credentials")
            except VerifyMismatchError:
                raise HTTPException(401, "Invalid credentials")
        sid = secrets.token_urlsafe(32)
        s.execute(
            "INSERT INTO sessions VALUES(?,?,?)", sid, login, int(time.time()) + 43200
        )
        response.set_cookie("sid", sid, httponly=True, samesite="strict", max_age=43200)
    return {"login": login}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    with database() as s:
        s.execute("DELETE FROM sessions WHERE token=?", request.cookies.get("sid", ""))
    response.delete_cookie("sid")
    return {"ok": True}


@app.get("/api/spaces")
def spaces(user: str = Depends(current)):
    with database() as s:
        return dict(
            user=user,
            spaces=s.rows("SELECT id,name FROM spaces WHERE owner=? ORDER BY id", user),
        )


@app.post("/api/spaces")
def create(data: Space, user: str = Depends(current)):
    with database() as s:
        r = s.one(
            "INSERT INTO spaces(owner,name) VALUES(?,?) ON CONFLICT DO NOTHING RETURNING id",
            user,
            data.name.strip(),
        )
        if not r:
            raise HTTPException(409, "Workspace exists")
        return r


@app.post("/api/w/{wid}/import")
def ingest(wid: int, data: Import, user: str = Depends(access)):
    try:
        if data.live:
            if user != os.getenv("SIGNAL_CONNECTOR_OWNER") or data.kind not in (
                "jira",
                "zendesk",
                "slack",
            ):
                raise HTTPException(403, "Live connection unavailable for this account")
            items = fetch(data.kind)
        else:
            items = demo() if data.kind == "demo" else convert(data.raw, data.kind)
    except (
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        OverflowError,
        OSError,
        csv.Error,
        httpx.HTTPError,
    ):
        raise HTTPException(
            422,
            "Check the export format, required fields, or server connection settings.",
        )
    vectors = encode([r["text"] for r in items])
    with database() as s:
        return {"added": s.insert(wid, items, vectors), "received": len(items)}


@app.get("/api/w/{wid}")
def dashboard(wid: int, user: str = Depends(access)):
    with database() as s:
        reports = [
            annotate(r)
            for r in s.rows(
                "SELECT id,body,source,segment,day FROM reports WHERE wid=? ORDER BY day DESC,id DESC",
                wid,
            )
        ]
        items = s.rows("SELECT * FROM decisions WHERE wid=? ORDER BY id DESC", wid)
        return dict(reports=reports, topics=summarize(reports), decisions=items)


@app.get("/api/w/{wid}/clusters")
def clusters(wid: int, user: str = Depends(access)):
    with database() as s:
        rows = s.docs(wid)
    return discover(rows, np.array([json.loads(r["vec"]) for r in rows]))


@app.post("/api/w/{wid}/search")
def search(wid: int, data: Ask, user: str = Depends(access)):
    started = time.perf_counter()
    q = encode([data.q])[0]
    with database() as s:
        rows = s.docs(wid, q)
    groups = {}
    for r in rows:
        groups.setdefault(r["body"], []).append(r)
    rows = [group[-1] for group in groups.values()]
    vectors = np.array([json.loads(r["vec"]) for r in rows])
    result = rank(
        [r["body"] for r in rows],
        vectors,
        data.q,
        q,
        data.mode,
        [r["distance"] for r in rows] if postgres() else None,
    )
    hits = [
        annotate(rows[t["position"]])
        | t
        | dict(mentions=len(groups[rows[t["position"]]["body"]]))
        for t in result
    ]
    ms = round((time.perf_counter() - started) * 1000)
    summary = (
        generate("Summarize reported problems relevant to " + data.q, hits)
        if data.generate and hits
        else None
    )
    return dict(
        hits=hits,
        ms=ms,
        summary=summary,
        fallback=bool(hits and data.generate and not summary),
    )


def stamp():
    return datetime.now(timezone.utc).isoformat()


@app.post("/api/w/{wid}/decisions")
def create_decision(wid: int, data: Decision, user: str = Depends(access)):
    ids = sorted(set(data.ids))
    with database() as s:
        docs = s.rows("SELECT id,body,source FROM reports WHERE wid=? ORDER BY id", wid)
        selected = [r for r in docs if r["id"] in ids]
        if len(selected) != len(ids):
            raise HTTPException(422, "Invalid evidence")
        text = draft(
            data.title, "Planned", [(r["id"], r["body"], r["source"]) for r in selected]
        )
        summary = (
            generate("Draft a product problem statement for " + data.title, selected)
            if data.generate
            else None
        )
        if summary:
            text += "\n\n## Model suggestions for review\n" + summary
        row = s.one(
            "INSERT INTO decisions(wid,title,refs,stage,revision,fingerprint) VALUES(?,?,?,'Planned',1,?) ON CONFLICT DO NOTHING RETURNING id",
            wid,
            data.title,
            json.dumps(ids),
            sha256(json.dumps([data.title, ids]).encode()).hexdigest(),
        )
        if not row:
            raise HTTPException(409, "Already saved on Roadmap")
        s.execute(
            "INSERT INTO versions VALUES(?,1,?,?,?)",
            row["id"],
            text,
            "Planned",
            stamp(),
        )
        return dict(id=row["id"], fallback=data.generate and not summary)


@app.get("/api/w/{wid}/decisions/{item}")
def versions(wid: int, item: int, user: str = Depends(access)):
    with database() as s:
        return s.rows(
            "SELECT v.* FROM versions v JOIN decisions d ON v.item=d.id WHERE d.wid=? AND d.id=? ORDER BY v.revision DESC",
            wid,
            item,
        )


@app.put("/api/w/{wid}/decisions/{item}")
def revise(wid: int, item: int, data: Revision, user: str = Depends(access)):
    with database() as s:
        if not s.execute(
            "UPDATE decisions SET revision=revision+1,stage=? WHERE wid=? AND id=? AND revision=?",
            data.stage,
            wid,
            item,
            data.revision,
        ).rowcount:
            raise HTTPException(409, "Version changed. Reload before editing.")
        s.execute(
            "INSERT INTO versions VALUES(?,?,?,?,?)",
            item,
            data.revision + 1,
            data.body,
            data.stage,
            stamp(),
        )
        return {"revision": data.revision + 1}


@app.get("/api/benchmark")
def benchmark(user: str = Depends(current)):
    return {
        key: dict(
            documents=json.loads((ROOT / f"data/{dataset}.json").read_text())[
                "documents"
            ],
            scores=json.loads((ROOT / f"data/{results}.json").read_text()),
        )
        for key, dataset, results in [
            ("development", "benchmark", "neural-results"),
            ("challenge", "challenge", "challenge-results"),
        ]
    }


if (ROOT / "web/out").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web/out", html=True), name="frontend")
