"""Bind verified workload subjects to local or shared serving quotas."""

import asyncio
import hashlib
import json
from collections import deque
from contextlib import closing
from dataclasses import dataclass, field
from math import ceil
from time import monotonic
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from platform_local.task_contract import TaskName
from platform_local.usage_integrity import token_count


class WorkloadPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]
    subject: Annotated[str, Field(min_length=1, max_length=200)]
    max_inflight: int = Field(ge=1, le=64)
    requests_per_minute: int = Field(ge=1, le=12000)
    max_output_tokens: int = Field(ge=1, le=128)
    allowed_models: list[Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]] | None = None
    allowed_tasks: list[TaskName] = Field(default_factory=list,max_length=2)
    require_task_contract: bool = Field(default=False,strict=True)
    tokens_per_minute: int | None = Field(default=None, ge=1)
    tokens_per_day: int | None = Field(default=None, ge=1)

    @field_validator("subject")
    @classmethod
    def printable_subject(cls, value: str) -> str:
        if not value.isprintable() or not value.strip():
            raise ValueError("Use an exact, printable identity-provider subject.")
        return value


@dataclass
class ActiveWorkload:
    policy: WorkloadPolicy
    admissions: deque[float] = field(default_factory=deque)
    inflight: int = 0
    tokens: dict[str, tuple[float, int]] = field(default_factory=dict)
    active_requests: set[str] = field(default_factory=set)

    def prune(self, now: float) -> None:
        while self.admissions and self.admissions[0] <= now - 60:
            self.admissions.popleft()

    def acquire(self, *, now: float | None = None) -> tuple[str | None, int]:
        now = monotonic() if now is None else now
        self.prune(now)
        if self.inflight >= self.policy.max_inflight:
            return "workload_concurrency_exceeded", 1
        if len(self.admissions) >= self.policy.requests_per_minute:
            return "workload_rate_exceeded", max(1, ceil(self.admissions[0] + 60 - now))
        self.admissions.append(now)
        self.inflight += 1
        return None, 0

    def release(self) -> None:
        self.inflight -= 1


class WorkloadLimiter:
    def __init__(self, policies: list[WorkloadPolicy]):
        self.base_policies = {p.name: p.model_copy(deep=True) for p in policies}
        self.policy_store = None
        self.by_subject = {p.subject: ActiveWorkload(p) for p in policies}
        if len(self.by_subject) != len(policies) or len({p.name for p in policies}) != len(policies):
            raise ValueError("Workload names and identity-provider subjects must be unique.")

    def attach_store(self, store):
        self.policy_store = store
        with store.write() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS workload_budget_overrides (
                    workload TEXT PRIMARY KEY, base_digest TEXT NOT NULL, version BIGINT NOT NULL,
                    policy TEXT NOT NULL, actor TEXT NOT NULL, changed_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workload_budget_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, workload TEXT NOT NULL,
                    actor TEXT NOT NULL, changed_at DOUBLE PRECISION NOT NULL, detail TEXT NOT NULL
                );
            """)

    def base_digest(self, name):
        policy = self.base_policies[name]
        # Default-deny task fields must not invalidate existing budget override receipts.
        excluded = {'allowed_tasks','require_task_contract'} if not policy.allowed_tasks and not policy.require_task_contract else set()
        return hashlib.sha256(policy.model_dump_json(exclude=excluded).encode()).hexdigest()

    def effective_policy(self, name, db):
        base = self.base_policies[name]
        override = db.execute("SELECT * FROM workload_budget_overrides WHERE workload = ?", (name,)).fetchone()
        if override and override["base_digest"] == self.base_digest(name):
            return base.model_copy(update=json.loads(override["policy"]))
        return base

    def refresh_sync(self):
        if self.policy_store is None:
            return
        with closing(self.policy_store.connect()) as db:
            for active in self.by_subject.values():
                active.policy = self.effective_policy(active.policy.name, db)

    async def refresh(self):
        if self.policy_store is not None:
            await asyncio.to_thread(self.refresh_sync)

    def control_snapshot(self):
        rows = self.summary()
        if self.policy_store is None:
            return rows
        with closing(self.policy_store.connect()) as db, db:
            self.policy_store.begin_snapshot(db)
            versions = {item["workload"]: item["version"] for item in db.execute("SELECT workload, version FROM workload_budget_overrides")}
            for row in rows:
                row.update(self.effective_policy(row["name"], db).model_dump(exclude={"subject"}))
                row["version"] = versions.get(row["name"], 0)
                row["ceilings"] = self.base_policies[row["name"]].model_dump(include={"tokens_per_minute", "tokens_per_day"})
        return rows

    def budget_versions(self):
        if self.policy_store is None:
            return {}
        with closing(self.policy_store.connect()) as db:
            return {row["workload"]: row["version"] for row in db.execute("SELECT workload, version FROM workload_budget_overrides")}

    def update_budget(self, name, limits, expected_version, actor, note):
        if self.policy_store is None or name not in self.base_policies:
            raise ValueError("Unknown workload.")
        base = self.base_policies[name]
        for key, value in limits.items():
            ceiling = getattr(base, key)
            if ceiling is not None and (value is None or value > ceiling):
                raise ValueError("Runtime budgets cannot exceed the signed configuration ceiling.")
        with self.policy_store.write() as db:
            old = db.execute("SELECT version FROM workload_budget_overrides WHERE workload = ?", (name,)).fetchone()
            version = old["version"] if old else 0
            if version != expected_version:
                from platform_local.release_store import ReleaseConflict
                raise ReleaseConflict("budget_version_conflict")
            now = self.policy_store.clock(db)
            db.execute("""INSERT INTO workload_budget_overrides VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(workload) DO UPDATE SET base_digest=excluded.base_digest, version=excluded.version,
                    policy=excluded.policy, actor=excluded.actor, changed_at=excluded.changed_at""",
                (name, self.base_digest(name), version + 1, json.dumps(limits), actor, now))
            db.execute("INSERT INTO workload_budget_events(workload, actor, changed_at, detail) VALUES (?, ?, ?, ?)",
                       (name, actor, now, json.dumps({"limits": limits, "note": note, "version": version + 1})))
        self.refresh_sync()
        return version + 1

    def get(self, subject: str | None) -> ActiveWorkload | None:
        return self.by_subject.get(subject)

    def summary(self) -> list[dict]:
        self.refresh_sync()
        now = monotonic()
        result = []
        for active in sorted(self.by_subject.values(), key=lambda item: item.policy.name):
            active.prune(now)
            policy = active.policy.model_dump(exclude={"subject"})
            result.append({**policy, "inflight": active.inflight, "admitted_last_minute": len(active.admissions),
                           "tokens_last_minute": sum(value for captured, value in active.tokens.values() if captured > now - 60),
                           "tokens_last_day": sum(value for captured, value in active.tokens.values() if captured > now - 86400),
                           "token_history_seconds": 86400})
        return result

    async def admit(self, workload: ActiveWorkload, request_id: str, *, reserved_tokens=0) -> tuple[str | None, int]:
        token_count(reserved_tokens)
        await self.refresh()
        now = monotonic()
        window = 86400
        workload.tokens = {key: row for key, row in workload.tokens.items() if row[0] > now - window}
        if request_id in workload.tokens or request_id in workload.active_requests:
            raise ValueError("Request was already admitted.")
        if len(workload.tokens) >= 50000:
            return "workload_accounting_capacity_exceeded", 60
        for seconds, budget in ((60, workload.policy.tokens_per_minute), (86400, workload.policy.tokens_per_day)):
            if budget is not None and sum(row[1] for row in workload.tokens.values() if row[0] > now - seconds) + reserved_tokens > budget:
                return "workload_token_budget_exceeded", 1 if seconds == 60 else 60
        result = workload.acquire(now=now)
        if result[0] is None:
            workload.tokens[request_id] = (now, reserved_tokens)
            workload.active_requests.add(request_id)
        return result

    async def complete(self, workload: ActiveWorkload, request_id: str, *, actual_tokens=None) -> None:
        owned = request_id in workload.active_requests
        if owned:
            workload.active_requests.remove(request_id)
            workload.release()
        if actual_tokens is not None:
            token_count(actual_tokens)
        if owned and actual_tokens is not None and request_id in workload.tokens:
            captured, reserved = workload.tokens[request_id]
            workload.tokens[request_id] = (captured, actual_tokens)


class SharedWorkloadLimiter(WorkloadLimiter):
    """Serialize admission across replicas and expire leases after an interrupted request."""

    def __init__(self, policies, store, timeout_seconds):
        super().__init__(policies)
        self.store = store
        self.timeout_seconds = timeout_seconds
        with store.write() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS workload_admissions (
                    request_id TEXT PRIMARY KEY, workload TEXT NOT NULL,
                    admitted_at DOUBLE PRECISION NOT NULL, expires_at DOUBLE PRECISION NOT NULL
                );
                CREATE INDEX IF NOT EXISTS workload_admissions_window
                    ON workload_admissions(workload, admitted_at);
                CREATE TABLE IF NOT EXISTS workload_token_reservations (
                    request_id TEXT PRIMARY KEY, workload TEXT NOT NULL,
                    admitted_at DOUBLE PRECISION NOT NULL, tokens BIGINT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS workload_tokens_window
                    ON workload_token_reservations(workload, admitted_at);
            """)

    def acquire_shared(self, policy: WorkloadPolicy, request_id: str, reserved_tokens=0):
        token_count(reserved_tokens)
        with self.store.write() as db:
            now = self.store.clock(db)
            if self.policy_store is not None:
                policy = self.effective_policy(policy.name, db)
            db.execute("DELETE FROM workload_admissions WHERE admitted_at <= ? AND expires_at <= ?", (now - 60, now))
            row = db.execute("""
                SELECT count(CASE WHEN expires_at > ? THEN 1 END) AS inflight,
                       count(CASE WHEN admitted_at > ? THEN 1 END) AS recent,
                       min(CASE WHEN admitted_at > ? THEN admitted_at END) AS oldest
                FROM workload_admissions WHERE workload = ?
            """, (now, now - 60, now - 60, policy.name)).fetchone()
            if row["inflight"] >= policy.max_inflight:
                return "workload_concurrency_exceeded", 1
            if row["recent"] >= policy.requests_per_minute:
                return "workload_rate_exceeded", max(1, ceil(row["oldest"] + 60 - now))
            db.execute("DELETE FROM workload_token_reservations WHERE admitted_at <= ?", (now - 86400,))
            for seconds, budget in ((60, policy.tokens_per_minute), (86400, policy.tokens_per_day)):
                if budget is not None:
                    used = db.execute("SELECT COALESCE(SUM(tokens), 0) AS used FROM workload_token_reservations "
                                      "WHERE workload = ? AND admitted_at > ?", (policy.name, now - seconds)).fetchone()["used"]
                    if used + reserved_tokens > budget:
                        return "workload_token_budget_exceeded", 1 if seconds == 60 else 60
            db.execute("INSERT INTO workload_token_reservations VALUES (?, ?, ?, ?)",
                       (request_id, policy.name, now, reserved_tokens))
            db.execute("INSERT INTO workload_admissions VALUES (?, ?, ?, ?)",
                       (request_id, policy.name, now, now + self.timeout_seconds + 15))
            return None, 0

    def finish_shared(self, request_id: str, actual_tokens=None):
        invalid = False
        if actual_tokens is not None:
            try:
                token_count(actual_tokens)
            except ValueError:
                invalid = True
        with self.store.write() as db:
            closed = db.execute("UPDATE workload_admissions SET expires_at = 0 "
                                "WHERE request_id = ? AND expires_at <> 0", (request_id,)).rowcount
            if closed == 1 and actual_tokens is not None and not invalid:
                db.execute("UPDATE workload_token_reservations SET tokens = ? WHERE request_id = ?",
                           (actual_tokens, request_id))
        if invalid:
            raise ValueError("Invalid token count.")

    async def admit(self, workload: ActiveWorkload, request_id: str, *, reserved_tokens=0) -> tuple[str | None, int]:
        pending = asyncio.create_task(asyncio.to_thread(self.acquire_shared, workload.policy, request_id, reserved_tokens))
        try:
            return await asyncio.shield(pending)
        except asyncio.CancelledError:
            def finish_after_cancel(task):
                if not task.cancelled() and task.exception() is None and task.result()[0] is None:
                    asyncio.create_task(self.complete(workload, request_id)).add_done_callback(self.consume_cleanup_error)

            pending.add_done_callback(finish_after_cancel)
            raise

    @staticmethod
    def consume_cleanup_error(task):
        if not task.cancelled():
            task.exception()

    async def complete(self, workload: ActiveWorkload, request_id: str, *, actual_tokens=None) -> None:
        await asyncio.to_thread(self.finish_shared, request_id, actual_tokens)

    def summary(self) -> list[dict]:
        self.refresh_sync()
        with closing(self.store.connect()) as db:
            now = self.store.clock(db)
            rows = db.execute("""
                SELECT workload, count(CASE WHEN expires_at > ? THEN 1 END) AS inflight,
                       count(CASE WHEN admitted_at > ? THEN 1 END) AS admitted_last_minute
                FROM workload_admissions WHERE admitted_at > ? OR expires_at > ? GROUP BY workload
            """, (now, now - 60, now - 60, now)).fetchall()
            token_rows = db.execute("""SELECT workload,
                COALESCE(SUM(CASE WHEN admitted_at > ? THEN tokens ELSE 0 END), 0) AS minute,
                COALESCE(SUM(tokens), 0) AS day FROM workload_token_reservations
                WHERE admitted_at > ? GROUP BY workload""", (now - 60, now - 86400)).fetchall()
        token_counts = {row["workload"]: row for row in token_rows}
        counts = {row["workload"]: row for row in rows}
        result = []
        for active in sorted(self.by_subject.values(), key=lambda item: item.policy.name):
            policy = active.policy.model_dump(exclude={"subject"})
            row = counts.get(active.policy.name)
            result.append({**policy, "inflight": row["inflight"] if row else 0,
                           "admitted_last_minute": row["admitted_last_minute"] if row else 0,
                           "tokens_last_minute": token_counts[active.policy.name]["minute"] if active.policy.name in token_counts else 0,
                           "tokens_last_day": token_counts[active.policy.name]["day"] if active.policy.name in token_counts else 0,
                           "token_history_seconds": 86400})
        return result
