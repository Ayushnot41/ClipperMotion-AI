"""SQLite records for the single-user, loopback studio."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

ROOT = Path(os.environ.get("CLIPPER_DATA", Path.home() / ".clippermotion")).resolve()


def uid():
    return uuid4().hex


@contextmanager
def db():
    ROOT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ROOT / "studio.sqlite", timeout=30)
    try:
        with con:
            yield con
    finally:
        con.close()


def initialize():
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, payload TEXT NOT NULL, PRIMARY KEY(kind,id))")


def put(kind, key, value):
    with db() as con:
        con.execute("INSERT OR REPLACE INTO records VALUES(?,?,?)", (kind, key, json.dumps(value)))
    return value


def read(kind, key):
    with db() as con:
        row = con.execute("SELECT payload FROM records WHERE kind=? AND id=?", (kind, key)).fetchone()
    return json.loads(row[0]) if row else None


def records(kind):
    with db() as con:
        rows = con.execute("SELECT payload FROM records WHERE kind=? ORDER BY rowid DESC", (kind,)).fetchall()
    return [json.loads(row[0]) for row in rows]


def modify(kind, key, fn):
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT payload FROM records WHERE kind=? AND id=?", (kind, key)).fetchone()
        if not row:
            raise KeyError(key)
        value = json.loads(row[0])
        fn(value)
        con.execute("UPDATE records SET payload=? WHERE kind=? AND id=?", (json.dumps(value), kind, key))
    return value


def remove(kind, key):
    with db() as con:
        return con.execute("DELETE FROM records WHERE kind=? AND id=?", (kind, key)).rowcount == 1
