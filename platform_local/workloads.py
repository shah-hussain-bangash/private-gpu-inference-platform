"""Bind verified workload subjects to local or shared serving quotas."""

import asyncio
from collections import deque
from contextlib import closing
from dataclasses import dataclass, field
from math import ceil
from time import monotonic
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WorkloadPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]
    subject: Annotated[str, Field(min_length=1, max_length=200)]
    max_inflight: int = Field(ge=1, le=64)
    requests_per_minute: int = Field(ge=1, le=12000)
    max_output_tokens: int = Field(ge=1, le=128)
    allowed_models: list[Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]] | None = None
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
        self.by_subject = {p.subject: ActiveWorkload(p) for p in policies}
        if len(self.by_subject) != len(policies) or len({p.name for p in policies}) != len(policies):
            raise ValueError("Workload names and identity-provider subjects must be unique.")

    def get(self, subject: str | None) -> ActiveWorkload | None:
        return self.by_subject.get(subject)

    def summary(self) -> list[dict]:
        now = monotonic()
        result = []
        for active in sorted(self.by_subject.values(), key=lambda item: item.policy.name):
            active.prune(now)
            policy = active.policy.model_dump(exclude={"subject"})
            result.append({**policy, "inflight": active.inflight, "admitted_last_minute": len(active.admissions)})
        return result

    async def admit(self, workload: ActiveWorkload, request_id: str, *, reserved_tokens=0) -> tuple[str | None, int]:
        now = monotonic()
        window = 86400 if workload.policy.tokens_per_day is not None else 60
        workload.tokens = {key: row for key, row in workload.tokens.items() if row[0] > now - window}
        for seconds, budget in ((60, workload.policy.tokens_per_minute), (86400, workload.policy.tokens_per_day)):
            if budget is not None and sum(row[1] for row in workload.tokens.values() if row[0] > now - seconds) + reserved_tokens > budget:
                return "workload_token_budget_exceeded", 1 if seconds == 60 else 60
        result = workload.acquire(now=now)
        if result[0] is None and reserved_tokens:
            workload.tokens[request_id] = (now, reserved_tokens)
        return result

    async def complete(self, workload: ActiveWorkload, request_id: str, *, actual_tokens=None) -> None:
        workload.release()
        if actual_tokens is not None and request_id in workload.tokens:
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
        with self.store.write() as db:
            now = self.store.clock(db)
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
            if reserved_tokens:
                db.execute("INSERT INTO workload_token_reservations VALUES (?, ?, ?, ?)",
                           (request_id, policy.name, now, reserved_tokens))
            db.execute("INSERT INTO workload_admissions VALUES (?, ?, ?, ?)",
                       (request_id, policy.name, now, now + self.timeout_seconds + 15))
            return None, 0

    def finish_shared(self, request_id: str, actual_tokens=None):
        with self.store.write() as db:
            db.execute("UPDATE workload_admissions SET expires_at = 0 WHERE request_id = ?", (request_id,))
            if actual_tokens is not None:
                db.execute("UPDATE workload_token_reservations SET tokens = ? WHERE request_id = ?",
                           (actual_tokens, request_id))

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
        with closing(self.store.connect()) as db:
            now = self.store.clock(db)
            rows = db.execute("""
                SELECT workload, count(CASE WHEN expires_at > ? THEN 1 END) AS inflight,
                       count(CASE WHEN admitted_at > ? THEN 1 END) AS admitted_last_minute
                FROM workload_admissions WHERE admitted_at > ? OR expires_at > ? GROUP BY workload
            """, (now, now - 60, now - 60, now)).fetchall()
        counts = {row["workload"]: row for row in rows}
        result = []
        for active in sorted(self.by_subject.values(), key=lambda item: item.policy.name):
            policy = active.policy.model_dump(exclude={"subject"})
            row = counts.get(active.policy.name)
            result.append({**policy, "inflight": row["inflight"] if row else 0,
                           "admitted_last_minute": row["admitted_last_minute"] if row else 0})
        return result
