"""Bounded, approval-linked traffic splits and per-stage quality gates."""

from math import ceil

from pydantic import BaseModel, ConfigDict, Field


class CanaryPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_percent: int = Field(default=0, ge=0, le=50)
    duration_seconds: int = Field(default=900, ge=60, le=3600)
    minimum_samples: int = Field(default=20, ge=5, le=1000)
    success_percent: float = Field(default=99, gt=0, le=100)
    p95_ms: int = Field(default=2000, ge=1, le=120000)

    def evidence(self, db, generation: int) -> dict:
        rows = db.execute("""
            SELECT outcome, duration_ms FROM inference_observations WHERE canary_generation = ?
            AND outcome IN ('completed', 'backend_failure', 'generation_timeout', 'cancelled')
        """, (generation,)).fetchall()
        count = len(rows)
        durations = sorted(row["duration_ms"] for row in rows if row["outcome"] == "completed")
        failed = count - len(durations)
        success = 100 * len(durations) / count if count else None
        p95 = durations[ceil(len(durations) * .95) - 1] if durations else None
        enough = count >= self.minimum_samples
        meets_targets = success is not None and success >= self.success_percent and p95 is not None and p95 <= self.p95_ms
        degraded = (enough and not meets_targets) or (failed >= 3 and success < self.success_percent)
        return {"samples": count, "minimum_samples": self.minimum_samples, "failed": failed,
                "success_percent": success, "p95_ms": p95,
                "passed": enough and meets_targets, "degraded": degraded}


def canary_bucket(request_id: str) -> int:
    # Gateway-generated UUIDv4 tails are random and contain no version or variant bits.
    return int(request_id[-8:], 16) % 100
