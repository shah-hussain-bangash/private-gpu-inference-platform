"""Bind verified workload subjects to bounded, process-local serving quotas."""

from collections import deque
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
