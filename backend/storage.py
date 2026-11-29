"""Project-local SQLite persistence and storage directory helpers."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parent


def _resolve_dir(env_name: str, default_subpath: str, base: Path = BACKEND_DIR) -> Path:
    raw = os.environ.get(env_name)
    if not raw:
        return (base / default_subpath).resolve()
    p = Path(raw)
    return (base / p).resolve() if not p.is_absolute() else p.resolve()


def data_root() -> Path:
    return _resolve_dir("CLIPPER_DATA", "data", BACKEND_DIR)


def storage_root() -> Path:
    if os.environ.get("CLIPPER_STORAGE"):
        return _resolve_dir("CLIPPER_STORAGE", "storage", BACKEND_DIR)
    # When tests override CLIPPER_DATA outside backend/data, isolate media storage too.
    if os.environ.get("CLIPPER_DATA"):
        return (data_root() / "storage").resolve()
    return (BACKEND_DIR / "storage").resolve()


def cache_root() -> Path:
    return _resolve_dir("XDG_CACHE_HOME", ".cache", BACKEND_DIR)


def tmp_root() -> Path:
    return (BACKEND_DIR / "tmp").resolve()


def uid() -> str:
    return uuid4().hex


@contextmanager
def db():
    root = data_root()
    root.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(root / "studio.sqlite", timeout=30)
    try:
        with con:
            yield con
    finally:
        con.close()


def initialize() -> None:
    data_root().mkdir(parents=True, exist_ok=True)
    sroot = storage_root()
    for sub in ("uploads", "media", "exports", "projects"):
        (sroot / sub).mkdir(parents=True, exist_ok=True)
    tmp_root().mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute(
            "CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, payload TEXT NOT NULL, PRIMARY KEY(kind,id))"
        )


def put(kind: str, key: str, value: dict[str, Any]) -> dict[str, Any]:
    with db() as con:
        con.execute(
            "INSERT OR REPLACE INTO records VALUES(?,?,?)",
            (kind, key, json.dumps(value, ensure_ascii=False)),
        )
    return value


def read(kind: str, key: str) -> dict[str, Any] | None:
    with db() as con:
        row = con.execute(
            "SELECT payload FROM records WHERE kind=? AND id=?", (kind, key)
        ).fetchone()
    return json.loads(row[0]) if row else None


def records(kind: str) -> list[dict[str, Any]]:
    with db() as con:
        rows = con.execute(
            "SELECT payload FROM records WHERE kind=? ORDER BY rowid DESC", (kind,)
        ).fetchall()
    return [json.loads(row[0]) for row in rows]


def modify(kind: str, key: str, fn: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT payload FROM records WHERE kind=? AND id=?", (kind, key)
        ).fetchone()
        if not row:
            raise KeyError(key)
        value = json.loads(row[0])
        fn(value)
        con.execute(
            "UPDATE records SET payload=? WHERE kind=? AND id=?",
            (json.dumps(value, ensure_ascii=False), kind, key),
        )
    return value


def remove(kind: str, key: str) -> bool:
    with db() as con:
        return (
            con.execute("DELETE FROM records WHERE kind=? AND id=?", (kind, key)).rowcount
            == 1
        )
