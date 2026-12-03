"""Durable, generation-checked release state for a single serving gateway."""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from time import time


class ReleaseConflict(Exception):
    pass


class ReleaseStore:
    def __init__(self, path: Path, initial: str, revisions: dict[str, str]):
        self.path = path
        self.revisions = revisions
        with closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            self.create_schema(db)
        with self.write() as db:
            self.initialize(db, initial)

    @staticmethod
    def create_schema(db):
        db.executescript("""
                CREATE TABLE IF NOT EXISTS revisions (
                    name TEXT PRIMARY KEY,
                    fingerprint TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS release_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    generation BIGINT NOT NULL,
                    active TEXT NOT NULL REFERENCES revisions(name),
                    previous TEXT REFERENCES revisions(name),
                    approval TEXT
                );
                CREATE TABLE IF NOT EXISTS release_events (
                    generation BIGINT PRIMARY KEY,
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    event_time BIGINT NOT NULL,
                    detail TEXT NOT NULL
                );
            """)

    def initialize(self, db, initial):
        for name, fingerprint in self.revisions.items():
            db.execute("INSERT INTO revisions VALUES (?, ?) ON CONFLICT(name) DO NOTHING", (name, fingerprint))
            saved = db.execute("SELECT fingerprint FROM revisions WHERE name = ?", (name,)).fetchone()
            if saved["fingerprint"] != fingerprint:
                raise ValueError(f"Revision {name} changed identity. Assign a new revision name.")
        db.execute(
            "INSERT INTO release_state VALUES (1, 0, ?, NULL, NULL) ON CONFLICT(id) DO NOTHING", (initial,),
        )
        state = self.read(db)
        if any(name is not None and name not in self.revisions for name in (state["active"], state["previous"])):
            raise ValueError("Keep the active and rollback revisions configured.")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=2)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def write(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def initialize_operations(db):
        columns = {row["name"] for row in db.execute("PRAGMA table_info(inference_observations)")}
        if "workload" not in columns:
            db.execute("ALTER TABLE inference_observations ADD COLUMN workload TEXT")

    @staticmethod
    def begin_snapshot(db):
        db.execute("BEGIN")

    @staticmethod
    def clock(db):
        return time()

    @staticmethod
    def read(db) -> dict:
        row = db.execute(
            "SELECT generation, active, previous, approval FROM release_state WHERE id = 1"
        ).fetchone()
        result = dict(row)
        result["approval"] = json.loads(row["approval"]) if row["approval"] else None
        return result

    def status(self) -> dict:
        with closing(self.connect()) as db:
            return self.read(db)

    def history(self, after: int, limit: int) -> list[dict]:
        with closing(self.connect()) as db:
            rows = db.execute(
                """SELECT * FROM release_events WHERE generation > ?
                   ORDER BY generation LIMIT ?""",
                (after, limit),
            ).fetchall()
        return [{**dict(row), "detail": json.loads(row["detail"])} for row in rows]

    def recent_history(self, limit: int) -> list[dict]:
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT * FROM release_events ORDER BY generation DESC LIMIT ?", (limit,),
            ).fetchall()
        return [{**dict(row), "detail": json.loads(row["detail"])} for row in rows]

    @staticmethod
    def expect_generation(state: dict, expected: int) -> None:
        if state["generation"] != expected:
            raise ReleaseConflict("generation_conflict")

    @staticmethod
    def save(db, state: dict, *, action: str, actor: str, revision: str, detail: dict) -> dict:
        state["generation"] += 1
        db.execute(
            "UPDATE release_state SET generation = ?, active = ?, previous = ?, approval = ? WHERE id = 1",
            (state["generation"], state["active"], state["previous"],
             json.dumps(state["approval"]) if state["approval"] else None),
        )
        db.execute(
            "INSERT INTO release_events VALUES (?, ?, ?, ?, ?, ?)",
            (state["generation"], action, actor, revision, int(time()), json.dumps(detail)),
        )
        return state

    def record_validation(self, expected: int, *, actor: str, detail: dict) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            state["approval"] = detail if detail["passed"] else None
            return self.save(db, state, action="validate", actor=actor, revision=detail["revision"], detail=detail)

    def switch(self, expected: int, *, action: str, actor: str, revision: str, policy: str, ttl: int) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            if action == "promote":
                approval = state["approval"]
                if (
                    not approval or approval["revision"] != revision or approval["policy"] != policy
                    or approval["fingerprint"] != self.revisions[revision]
                    or not 0 <= time() - approval["checked_at"] <= ttl
                ):
                    raise ReleaseConflict("candidate_requires_validation")
                state["previous"] = state["active"]
            else:
                if state["previous"] is None or revision != state["previous"]:
                    raise ReleaseConflict("rollback_target_unavailable")
                state["previous"] = None
            old = state["active"]
            state["active"] = revision
            state["approval"] = None
            return self.save(db, state, action=action, actor=actor, revision=revision, detail={"from": old})
