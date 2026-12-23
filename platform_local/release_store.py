"""Durable, generation-checked release state."""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from time import time
from uuid import uuid4

from platform_local.canary import CanaryPolicy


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
                CREATE TABLE IF NOT EXISTS release_canary (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    revision TEXT NOT NULL REFERENCES revisions(name),
                    percent INTEGER NOT NULL,
                    generation BIGINT NOT NULL,
                    expires_at BIGINT NOT NULL,
                    policy TEXT NOT NULL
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
        if state["canary"] and state["canary"]["revision"] not in self.revisions:
            raise ValueError("Keep the canary revision configured until the rollout is stopped.")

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
    def operation_columns(db):
        return {row["name"] for row in db.execute("PRAGMA table_info(inference_observations)")}

    @staticmethod
    def begin_snapshot(db):
        db.execute("BEGIN")

    @staticmethod
    def clock(db):
        return time()

    @staticmethod
    def read(db) -> dict:
        row = db.execute(
            """SELECT state.generation, state.active, state.previous, state.approval,
                      canary.revision AS canary_revision, canary.percent AS canary_percent,
                      canary.generation AS canary_generation, canary.expires_at AS canary_expires_at,
                      canary.policy AS canary_policy
               FROM release_state AS state LEFT JOIN release_canary AS canary ON canary.id = state.id
               WHERE state.id = 1"""
        ).fetchone()
        result = dict(row)
        result["approval"] = json.loads(row["approval"]) if row["approval"] else None
        revision = result.pop("canary_revision")
        canary = {key: result.pop("canary_" + key) for key in ("percent", "generation", "expires_at", "policy")}
        result["canary"] = {**canary, "revision": revision} if revision else None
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

    def recent_history(self, limit: int, *, action: str | None = None) -> list[dict]:
        query = "SELECT * FROM release_events"
        parameters = (limit,)
        if action is not None:
            query += " WHERE action = ?"
            parameters = (action, limit)
        with closing(self.connect()) as db:
            rows = db.execute(
                query + " ORDER BY generation DESC LIMIT ?", parameters,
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

    def begin_validation(self, expected: int, *, actor: str, revision: str) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            if state["canary"]:
                raise ReleaseConflict("stop_canary_before_validation")
            if revision not in self.revisions or revision == state["active"]:
                raise ReleaseConflict("validation_target_unavailable")
            if not state["approval"]:
                return state
            previous = state["approval"]["revision"]
            state["approval"] = None
            return self.save(db, state, action="validate_start", actor=actor, revision=revision,
                             detail={"reason": "prior_approval_invalidated", "prior_revision": previous})

    def record_validation(self, expected: int, *, actor: str, detail: dict) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            if state["canary"]:
                raise ReleaseConflict("stop_canary_before_validation")
            state["approval"] = detail if detail.get("passed") is True else None
            return self.save(db, state, action="validate", actor=actor, revision=detail["revision"], detail=detail)

    def begin_evidence_check(self, expected: int) -> str | None:
        """Commit a fail-closed replay intent before reading mutable evidence."""
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            approval = state["approval"]
            if not isinstance(approval, dict) or approval.get("passed") is not True:
                raise ReleaseConflict("candidate_requires_validation")
            if "evidence_check_pending" in approval:
                return None
            ticket = uuid4().hex
            approval["evidence_check_pending"] = ticket
            db.execute("UPDATE release_state SET approval = ? WHERE id = 1", (json.dumps(approval),))
        return ticket

    @staticmethod
    def complete_evidence_check(db, state: dict, ticket: str) -> None:
        """Consume only this replay's intent inside the caller's transaction."""
        if (type(ticket) is not str or len(ticket) != 32
                or any(char not in "0123456789abcdef" for char in ticket)):
            raise ReleaseConflict("evidence_check_receipt_conflict")
        approval = state["approval"]
        if not isinstance(approval, dict) or approval.get("evidence_check_pending") != ticket:
            raise ReleaseConflict("evidence_check_receipt_conflict")
        del approval["evidence_check_pending"]
        db.execute("UPDATE release_state SET approval = ? WHERE id = 1", (json.dumps(approval),))

    def finish_evidence_check(self, expected: int, ticket: str) -> None:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            self.complete_evidence_check(db, state, ticket)

    def invalidate_evidence(self, expected: int, *, actor: str) -> dict:
        """Atomically revoke observed stale approval/canary, preserving active/previous."""
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            approval, canary = state['approval'], state['canary']
            if not approval and not canary:
                return state
            revision = approval['revision'] if approval else canary['revision']
            self.clear_canary(db, state)
            state['approval'] = None
            return self.save(db, state, action='evidence_invalidated', actor=actor, revision=revision,
                             detail={'reason':'release_evidence_changed'})

    def require_approval(self, state, revision, policy, ttl, now):
        approval = state["approval"]
        if isinstance(approval, dict) and "evidence_check_pending" in approval:
            raise ReleaseConflict("candidate_evidence_check_pending")
        if (
            not approval or approval.get('passed') is not True or approval["revision"] != revision or approval["policy"] != policy
            or approval["fingerprint"] != self.revisions[revision]
            or not 0 <= now - approval["checked_at"] <= ttl
        ):
            raise ReleaseConflict("candidate_requires_validation")
        return approval

    def canary_status(self, limits: CanaryPolicy) -> dict:
        with closing(self.connect()) as db, db:
            self.begin_snapshot(db)
            state = self.read(db)
            evidence = limits.evidence(db, state["canary"]["generation"]) if state["canary"] else None
            return {"release": state, "max_percent": limits.max_percent, "evidence": evidence,
                    "expired": bool(state["canary"] and state["canary"]["expires_at"] <= self.clock(db))}

    def set_canary(self, expected: int, *, actor: str, revision: str, percent: int, policy: str,
                   ttl: int, limits: CanaryPolicy, evidence_ticket: str | None = None) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            if evidence_ticket is not None:
                self.complete_evidence_check(db, state, evidence_ticket)
            now = int(self.clock(db))
            approval = self.require_approval(state, revision, policy, ttl, now)
            current = state["canary"]
            if revision == state["active"] or not 1 <= percent <= limits.max_percent:
                raise ReleaseConflict("canary_percentage_unavailable")
            evidence = None
            expires = min(now + limits.duration_seconds, approval["checked_at"] + ttl)
            if current:
                if current["revision"] != revision or current["policy"] != policy or current["expires_at"] <= now:
                    raise ReleaseConflict("stop_existing_canary")
                if percent == current["percent"]:
                    return state
                evidence = limits.evidence(db, current["generation"])
                if percent > current["percent"] and not evidence["passed"]:
                    raise ReleaseConflict("canary_gate_pending_or_failed")
                expires = current["expires_at"]
            elif percent > 5:
                raise ReleaseConflict("start_canary_at_five_percent_or_less")
            if expires <= now:
                raise ReleaseConflict("candidate_requires_validation")
            stage = state["generation"] + 1
            db.execute("""INSERT INTO release_canary VALUES (1, ?, ?, ?, ?, ?)
                       ON CONFLICT(id) DO UPDATE SET revision=excluded.revision, percent=excluded.percent,
                       generation=excluded.generation, expires_at=excluded.expires_at, policy=excluded.policy""",
                       (revision, percent, stage, expires, policy))
            state["canary"] = {"revision": revision, "percent": percent, "generation": stage,
                               "expires_at": expires, "policy": policy}
            return self.save(db, state, action="canary_set", actor=actor, revision=revision,
                             detail={"percent": percent, "expires_at": expires, "prior_evidence": evidence})

    @staticmethod
    def clear_canary(db, state):
        if state["canary"]:
            db.execute("DELETE FROM release_canary WHERE id = 1")
            state["canary"] = None

    def stop_canary(self, expected: int, *, actor: str, reason: str, limits: CanaryPolicy) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            current = state["canary"]
            if not current:
                raise ReleaseConflict("no_active_canary")
            evidence = limits.evidence(db, current["generation"])
            if reason == "quality_gate_failed" and not evidence["degraded"]:
                return state
            self.clear_canary(db, state)
            state["approval"] = None
            return self.save(db, state, action="canary_stop", actor=actor, revision=current["revision"],
                             detail={"reason": reason, "percent": current["percent"], "evidence": evidence})

    def switch(self, expected: int, *, action: str, actor: str, revision: str, policy: str, ttl: int,
               limits: CanaryPolicy | None = None, evidence_ticket: str | None = None) -> dict:
        with self.write() as db:
            state = self.read(db)
            self.expect_generation(state, expected)
            evidence = None
            if action == "promote":
                if evidence_ticket is not None:
                    self.complete_evidence_check(db, state, evidence_ticket)
                now = int(self.clock(db))
                self.require_approval(state, revision, policy, ttl, now)
                if state["canary"] or (limits and limits.max_percent):
                    canary = state["canary"]
                    if (not limits or not limits.max_percent or not canary or canary["revision"] != revision or canary["policy"] != policy
                            or canary["expires_at"] <= now):
                        raise ReleaseConflict("candidate_requires_live_canary")
                    evidence = limits.evidence(db, canary["generation"])
                    if not evidence["passed"]:
                        raise ReleaseConflict("canary_gate_pending_or_failed")
                state["previous"] = state["active"]
            else:
                if state["previous"] is None or revision != state["previous"]:
                    raise ReleaseConflict("rollback_target_unavailable")
                state["previous"] = None
            old = state["active"]
            state["active"] = revision
            state["approval"] = None
            self.clear_canary(db, state)
            detail = {"from": old}
            if evidence:
                detail["canary_evidence"] = evidence
            return self.save(db, state, action=action, actor=actor, revision=revision, detail=detail)
