"""Workspace-scoped storage. SQLite by default, PostgreSQL via DATABASE_URL."""

from contextlib import contextmanager
import os, sqlite3, json
from hashlib import sha256


def postgres():
    return bool(os.getenv("DATABASE_URL"))


class Store:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, *args):
        return self.db.execute(sql.replace("?", "%s") if postgres() else sql, args)

    def rows(self, sql, *args):
        return [dict(x) for x in self.execute(sql, *args).fetchall()]

    def one(self, sql, *args):
        row = self.execute(sql, *args).fetchone()
        return dict(row) if row else None

    def docs(self, wid, query=None):
        if query is not None and postgres():
            return self.rows(
                "SELECT *,embedding::text AS vec,embedding <=> ?::vector AS distance FROM reports WHERE wid=? ORDER BY id",
                json.dumps(query.tolist()),
                wid,
            )
        cols = "*,embedding::text AS vec" if postgres() else "*,embedding AS vec"
        return self.rows(f"SELECT {cols} FROM reports WHERE wid=? ORDER BY id", wid)

    def insert(self, wid, items, vectors):
        placeholder = "?::vector" if postgres() else "?"
        count = 0
        for r, vec in zip(items, vectors, strict=True):
            count += self.execute(
                f"INSERT INTO reports(wid,body,source,segment,day,fingerprint,embedding) VALUES(?,?,?,?,?,?,{placeholder}) ON CONFLICT DO NOTHING",
                wid,
                r["text"],
                r["source"],
                r["segment"],
                r["day"],
                sha256(json.dumps(r, sort_keys=True).encode()).hexdigest(),
                json.dumps(vec.tolist()),
            ).rowcount
        return count


@contextmanager
def database():
    if postgres():
        import psycopg
        from psycopg.rows import dict_row

        db = psycopg.connect(
            os.environ["DATABASE_URL"], row_factory=dict_row, prepare_threshold=None
        )
    else:
        db = sqlite3.connect(os.getenv("SIGNAL_FILE", "studio.db"), timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield Store(db)
    finally:
        db.close()


def initialize():
    with database() as s:
        if postgres():
            s.execute("CREATE EXTENSION IF NOT EXISTS vector")
        identity = "SERIAL" if postgres() else "INTEGER"
        vec = "vector(384)" if postgres() else "TEXT"
        for statement in [
            "CREATE TABLE IF NOT EXISTS accounts(login TEXT PRIMARY KEY, password TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,login TEXT REFERENCES accounts,expiry BIGINT)",
            f"CREATE TABLE IF NOT EXISTS spaces(id {identity} PRIMARY KEY,owner TEXT REFERENCES accounts,name TEXT NOT NULL,UNIQUE(owner,name))",
            f"CREATE TABLE IF NOT EXISTS reports(id {identity} PRIMARY KEY,wid INTEGER REFERENCES spaces,body TEXT,source TEXT,segment TEXT,day TEXT,fingerprint TEXT NOT NULL,embedding {vec},UNIQUE(wid,fingerprint))",
            f"CREATE TABLE IF NOT EXISTS decisions(id {identity} PRIMARY KEY,wid INTEGER REFERENCES spaces,title TEXT,refs TEXT,stage TEXT,revision INTEGER,fingerprint TEXT NOT NULL,UNIQUE(wid,fingerprint))",
            "CREATE TABLE IF NOT EXISTS versions(item INTEGER REFERENCES decisions,revision INTEGER,body TEXT,stage TEXT,created TEXT,PRIMARY KEY(item,revision))",
        ]:
            s.execute(statement)
