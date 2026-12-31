"""Small SQLite repository with atomic, version-checked human decisions."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

from .domain import Handoff


class MissingCase(Exception):
    pass


class Conflict(Exception):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS cases (
                  id TEXT PRIMARY KEY, channel TEXT NOT NULL, message TEXT NOT NULL,
                  created_at TEXT NOT NULL, handoff TEXT NOT NULL, draft TEXT NOT NULL,
                  status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected')),
                  version INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS audit (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(id),
                  at TEXT NOT NULL, action TEXT NOT NULL, actor TEXT NOT NULL,
                  note TEXT NOT NULL, draft TEXT
                );
                CREATE INDEX IF NOT EXISTS audit_case ON audit(case_id, id);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, channel: str, message: str, handoff: Handoff) -> dict:
        case_id = str(uuid4())
        at = now()
        with self.connect() as db:
            db.execute("INSERT INTO cases VALUES (?, ?, ?, ?, ?, ?, 'pending', 1)",
                       (case_id, channel, message, at, handoff.model_dump_json(), handoff.draft))
            db.execute("INSERT INTO audit(case_id, at, action, actor, note, draft) VALUES (?, ?, ?, ?, ?, ?)",
                       (case_id, at, "created", "agent", "Source-grounded handoff created", handoff.draft))
        return self.get(case_id)

    @staticmethod
    def decode(row):
        item = dict(row)
        item["handoff"] = json.loads(item["handoff"])
        return item

    def list(self) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT * FROM cases ORDER BY created_at DESC, rowid DESC LIMIT 250").fetchall()
        return [self.decode(row) for row in rows]

    def get(self, case_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
            if row is None:
                raise MissingCase()
            item = self.decode(row)
            item["audit"] = [dict(a) for a in db.execute(
                "SELECT at, action, actor, note, draft FROM audit WHERE case_id=? ORDER BY id",
                (case_id,)).fetchall()]
            return item

    def decide(self, case_id: str, version: int, action: str, draft: str, note: str) -> dict:
        status = {"save": "pending", "approve": "approved", "reject": "rejected"}[action]
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT status, version FROM cases WHERE id=?", (case_id,)).fetchone()
            if existing is None:
                raise MissingCase()
            if existing["status"] != "pending" or existing["version"] != version:
                raise Conflict()
            db.execute("UPDATE cases SET status=?, draft=?, version=version+1 WHERE id=?",
                       (status, draft, case_id))
            db.execute("INSERT INTO audit(case_id, at, action, actor, note, draft) VALUES (?, ?, ?, ?, ?, ?)",
                       (case_id, now(), action, "local-reviewer", note, draft))
        return self.get(case_id)
