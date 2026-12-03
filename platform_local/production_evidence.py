"""Store reviewed production-readiness evidence without changing serving state."""

from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from platform_local.release_store import ReleaseStore


TRACKS = {
    "gpu": (
        "GPU hardware measurements", "Bilingual model quality", "Capacity targets",
    ),
    "recovery_cost": (
        "Timed serving recovery", "Matched hosting comparison", "Attributable cost",
    ),
    "staging": (
        "Staging identity", "State backup and restore", "Network isolation",
        "Alert delivery", "Operational sign-off",
    ),
}
CHECKS = tuple(name for names in TRACKS.values() for name in names)
TABLES = (
    "revisions", "release_state", "release_events", "inference_observations",
    "benchmark_reports", "operation_incidents",
)
GitSHA = Annotated[str, Field(pattern=r"^[a-f0-9]{40}$")]
EvidenceHash = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Deployment = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")]
EvidenceStatus = Literal["pending", "passed", "failed", "attested"]


class EvidenceCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: EvidenceStatus = "pending"
    detail: Annotated[str, Field(min_length=1, max_length=450)] = "Awaiting evidence."
    sha256: EvidenceHash | None = None

    @model_validator(mode="after")
    def require_digest(self):
        if self.status in {"passed", "failed"} and self.sha256 is None:
            raise ValueError("Measured evidence requires a source digest.")
        return self


class ProductionReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    git_revision: GitSHA
    deployment: Deployment
    checks: dict[str, EvidenceCheck]

    @model_validator(mode="after")
    def validate_checks(self):
        if set(self.checks) != set(CHECKS):
            raise ValueError("Provide all canonical readiness checks.")
        attested = {"Network isolation", "Alert delivery", "Operational sign-off"}
        for name, check in self.checks.items():
            if name in attested and check.status not in {"attested", "pending"}:
                raise ValueError("The network, paging, and sign-off checks require operator attestation.")
            if name not in attested and check.status == "attested":
                raise ValueError("Measured checks cannot be satisfied by an attestation.")
        return self

    def summary(self) -> dict[str, str]:
        result = {}
        for track, names in TRACKS.items():
            statuses = {self.checks[name].status for name in names}
            result[track] = "failed" if "failed" in statuses else "pending" if "pending" in statuses else "recorded"
        return result


class ReviewStore:
    def __init__(self, store: ReleaseStore):
        self.store = store
        with store.write() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS production_reviews (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    digest TEXT UNIQUE NOT NULL,
                    recorded_at TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    report TEXT NOT NULL
                )
            """)

    @staticmethod
    def decode(row) -> dict | None:
        if row is None:
            return None
        review = ProductionReview.model_validate_json(row["report"])
        return {
            "id": row["digest"], "recorded_at": row["recorded_at"], "actor": row["actor"],
            "report": review.model_dump(mode="json"), "tracks": review.summary(),
        }

    def latest(self) -> dict | None:
        with closing(self.store.connect()) as db:
            return self.decode(db.execute(
                "SELECT * FROM production_reviews ORDER BY sequence DESC LIMIT 1"
            ).fetchone())

    def save(self, review: ProductionReview, actor: str) -> dict:
        canonical = ProductionReview(
            git_revision=review.git_revision, deployment=review.deployment,
            checks={name: review.checks[name] for name in CHECKS},
        ).model_dump_json()
        digest = sha256(canonical.encode()).hexdigest()
        with self.store.write() as db:
            db.execute(
                "INSERT INTO production_reviews(digest, recorded_at, actor, report) VALUES (?, ?, ?, ?) ON CONFLICT(digest) DO NOTHING",
                (digest, datetime.now(timezone.utc).isoformat(), actor, canonical),
            )
            row = db.execute("SELECT * FROM production_reviews WHERE digest = ?", (digest,)).fetchone()
            db.execute("""
                DELETE FROM production_reviews WHERE sequence NOT IN (
                    SELECT sequence FROM production_reviews ORDER BY sequence DESC LIMIT 50
                )
            """)
        return self.decode(row)
