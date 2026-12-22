"""SQLite checkpoints. A transition and its payload are committed together."""

import hashlib
import json
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

from .config import event
from .domain import Ticket, now

type Data = dict[str, Any]
GRAPH = {
    "RECEIVED": {"TRIAGED", "NEEDS_INFO", "ESCALATED"},
    "TRIAGED": {"DIAGNOSED", "ESCALATED"},
    "DIAGNOSED": {"PLANNED", "ESCALATED"},
    "PLANNED": {"AWAITING_APPROVAL", "ESCALATED"},
    "NEEDS_INFO": {"RECEIVED", "ESCALATED"},
    "AWAITING_APPROVAL": {"APPROVED", "REJECTED", "STALE", "ESCALATED"},
    "APPROVED": {"WRITTEN_BACK", "STALE", "WRITE_FAILED", "ESCALATED"},
    "WRITE_FAILED": {"APPROVED", "ESCALATED", "STALE"},
    "STALE": {"RECEIVED", "ESCALATED"},
    "ESCALATED": set(),
    "WRITTEN_BACK": set(),
    "REJECTED": set(),
}


class Conflict(Exception):
    pass


def dump(data: Any) -> str:
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(plan: Data) -> str:
    return hashlib.sha256(dump(plan).encode()).hexdigest()


class Store:
    def __init__(self, path: str, profile: str = "demo") -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, incident TEXT UNIQUE, state TEXT, created TEXT, updated TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY, run TEXT, kind TEXT, at TEXT, data TEXT);
        CREATE INDEX IF NOT EXISTS trace ON journal(run,seq);
        CREATE TABLE IF NOT EXISTS simulated(kind TEXT,key TEXT,data TEXT,PRIMARY KEY(kind,key));
        """)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO profile VALUES(1,?)", (profile,))
            if self.db.execute("SELECT name FROM profile").fetchone()[0] != profile:
                raise ValueError("Database belongs to another backend")

    def _record(self, run: str, kind: str, data: Data) -> None:
        self.db.execute(
            "INSERT INTO journal(run,kind,at,data) VALUES(?,?,?,?)",
            (run, kind, now().isoformat(), dump(data)),
        )

    def record(self, run: str, kind: str, **data: Any) -> None:
        with self.lock, self.db:
            self._record(run, kind, data)

    def trace(self, run: str) -> list[Data]:
        with self.lock:
            return [
                dict(at=r["at"], kind=r["kind"], data=json.loads(r["data"]))
                for r in self.db.execute("SELECT * FROM journal WHERE run=? ORDER BY seq", (run,))
            ]

    def receive(self, t: Ticket) -> str:
        with self.lock, self.db:
            row = self.db.execute("SELECT id FROM runs WHERE incident=?", (t.id,)).fetchone()
            if row:
                return str(row[0])
            uid = uuid.uuid4().hex
            ts = now().isoformat()
            self.db.execute(
                "INSERT INTO runs VALUES(?,?,?,?,?,?)",
                (uid, t.id, "RECEIVED", ts, ts, dump({"ticket": t.model_dump(mode="json")})),
            )
            self._record(
                uid,
                "transition",
                dict(previous=None, state="RECEIVED", actor="poller", reason="Incident received"),
            )
            return uid

    def get(self, uid: str) -> Data:
        with self.lock:
            r = self.db.execute("SELECT * FROM runs WHERE id=?", (uid,)).fetchone()
            if not r:
                raise KeyError(uid)
            return {**dict(r), "data": json.loads(r["data"])}

    def all(self) -> list[Data]:
        with self.lock:
            return [
                self.get(r[0]) for r in self.db.execute("SELECT id FROM runs ORDER BY created DESC")
            ]

    def move(
        self,
        row: Data,
        state: str,
        actor: str,
        reason: str,
        data: Data,
        records: list[tuple[str, Data]] | None = None,
    ) -> None:
        old = row["state"]
        if state not in GRAPH[old]:
            raise Conflict("Invalid transition")
        with self.lock, self.db:
            changed = self.db.execute(
                "UPDATE runs SET state=?,updated=?,data=? WHERE id=? AND state=? AND updated=?",
                (state, now().isoformat(), dump(data), row["id"], old, row["updated"]),
            )
            if not changed.rowcount:
                raise Conflict("Run changed. Refresh and review again.")
            for kind, details in records or []:
                self._record(row["id"], kind, details)
            self._record(
                row["id"], "transition", dict(previous=old, state=state, actor=actor, reason=reason)
            )
        event("transition", row["id"], state)

    def authorized(self, uid: str, plan: Data) -> bool:
        with self.lock:
            row = self.get(uid)
            decisions = [item["data"] for item in self.trace(uid) if item["kind"] == "approval"]
            return bool(
                row["state"] == "APPROVED"
                and decisions
                and decisions[-1]["decision"] == "approve"
                and decisions[-1]["hash"] == digest(plan)
                and row["data"]["plan"] == plan
                and plan["run"] == uid
                and plan["ticket"]["id"] == row["incident"]
            )
