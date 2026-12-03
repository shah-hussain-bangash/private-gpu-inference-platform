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
STAGING_CHECKLIST = {
    "gpu": (
        "NVIDIA and vLLM deployment",
        "Record GPU utilization, peak VRAM, throughput, p95 latency, and error rate under representative load.",
        ("GPU hardware measurements", "Capacity targets", "Bilingual model quality"),
    ),
    "canary": (
        "Canary and failover",
        "Archive the 5% rollout, forced failure, and measured time for traffic to return to stable.",
        ("GPU canary and failover", "Timed serving recovery"),
    ),
    "integrations": (
        "NAWA and on-call integrations",
        "Capture a deployed NAWA request trace and confirm receipt in the intended on-call destination.",
        ("NAWA document trace", "Alert delivery"),
    ),
    "recovery": (
        "Disaster recovery and security",
        "Verify an isolated restore from off-host storage, record recovery time and data loss, and test identity and network controls.",
        ("State backup and restore", "Recovery time and data loss", "Staging identity", "Network isolation"),
    ),
    "cost": (
        "Operating cost",
        "Record actual billed spend and successful request count for the same window, including cost per 1,000 successes.",
        ("Cost per 1,000 successful requests",),
    ),
}
CHECKLIST_KEYS = tuple(dict.fromkeys(name for _, _, checks in STAGING_CHECKLIST.values() for name in checks))
ALL_CHECKS = tuple(dict.fromkeys((*CHECKS, *CHECKLIST_KEYS)))
ATTESTED_CHECKS = {"Network isolation", "Alert delivery", "Operational sign-off"}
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
        if not set(CHECKS) <= self.checks.keys() <= set(ALL_CHECKS):
            raise ValueError("Provide all canonical readiness checks.")
        for name, check in self.checks.items():
            if name in ATTESTED_CHECKS and check.status not in {"attested", "pending"}:
                raise ValueError("The network, paging, and sign-off checks require operator attestation.")
            if name not in ATTESTED_CHECKS and check.status == "attested":
                raise ValueError("Measured checks cannot be satisfied by an attestation.")
        return self

    def summary(self) -> dict[str, str]:
        result = {}
        for track, names in TRACKS.items():
            statuses = {self.checks[name].status for name in names}
            result[track] = "failed" if "failed" in statuses else "pending" if "pending" in statuses else "recorded"
        return result


class ChecklistUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    git_revision: GitSHA
    deployment: Deployment
    name: str
    check: EvidenceCheck
    base_review: EvidenceHash | None = None

    @model_validator(mode="after")
    def validate_check(self):
        if self.name not in CHECKLIST_KEYS:
            raise ValueError("Choose a staging checklist check.")
        if self.name in ATTESTED_CHECKS:
            allowed = {"pending", "attested"}
        else:
            allowed = {"pending", "passed", "failed"}
        if self.check.status not in allowed:
            raise ValueError("This check requires a different form of evidence.")
        return self


class ReviewChanged(Exception):
    pass


def staging_checklist(review: dict | None, revision: str) -> list[dict]:
    report = review["report"] if review and review["report"]["git_revision"] == revision else None
    checks = report["checks"] if report else {}
    result = []
    for key, (title, required, names) in STAGING_CHECKLIST.items():
        items = [{"name": name, "attestation": name in ATTESTED_CHECKS,
                  **(checks.get(name) or EvidenceCheck().model_dump())} for name in names]
        statuses = {item["status"] for item in items}
        status = "failed" if "failed" in statuses else "pending" if "pending" in statuses else "recorded"
        result.append({"key": key, "title": title, "required": required, "checks": items, "status": status})
    return result


def launch_review(review: dict | None, revision: str, *, demo: bool) -> dict:
    current = review if review and review["report"]["git_revision"] == revision else None
    cards = staging_checklist(current, revision)
    signoff = current["report"]["checks"].get("Operational sign-off") if current else None
    gates = [{"title": item["title"], "status": item["status"]} for item in cards]
    gates.append({"title": "Operational sign-off",
                  "status": "recorded" if signoff and signoff["status"] == "attested" else "pending"})
    recorded = sum(item["status"] == "recorded" for item in gates)
    blocked = sum(item["status"] == "failed" for item in gates)
    return {"recorded": recorded, "blocked": blocked, "total": len(gates), "gates": gates,
            "production_evidence_complete": not demo and recorded == len(gates),
            "review_id": current["id"] if current else None,
            "deployment": current["report"]["deployment"] if current else None,
            "signoff": signoff}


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

    def current(self, db) -> dict | None:
        return self.decode(db.execute("SELECT * FROM production_reviews ORDER BY sequence DESC LIMIT 1").fetchone())

    @staticmethod
    def targets(review, git_revision, deployment):
        return review and (review["report"]["git_revision"], review["report"]["deployment"]) == (git_revision, deployment)

    def save(self, review: ProductionReview, actor: str) -> dict:
        with self.store.write() as db:
            latest = self.current(db)
            if self.targets(latest, review.git_revision, review.deployment):
                extra = {name: EvidenceCheck.model_validate(check) for name, check in latest["report"]["checks"].items()
                         if name not in CHECKS and name not in review.checks}
                review = ProductionReview(git_revision=review.git_revision, deployment=review.deployment,
                                          checks={**extra, **review.checks})
                if latest["report"] == review.model_dump(mode="json"):
                    return latest
            return self.archive(db, review, actor, latest_id=latest["id"] if latest else None)

    def history(self, deployment: str | None, git_revision: str | None) -> list[dict]:
        with closing(self.store.connect()) as db:
            rows = db.execute("SELECT * FROM production_reviews ORDER BY sequence DESC LIMIT 50").fetchall()
        result = []
        for row in rows:
            review = self.decode(row)
            report = review["report"]
            if (deployment and report["deployment"] != deployment) or (
                git_revision and report["git_revision"] != git_revision
            ):
                continue
            result.append({**{key: review[key] for key in ("id", "recorded_at")},
                           "deployment": report["deployment"], "git_revision": report["git_revision"]})
        return result

    def by_id(self, digest: str) -> dict | None:
        with closing(self.store.connect()) as db:
            return self.decode(db.execute("SELECT * FROM production_reviews WHERE digest = ?", (digest,)).fetchone())

    def update_check(self, update: ChecklistUpdate, actor: str) -> dict:
        return self.merge_checks(update.git_revision, update.deployment, update.base_review, {update.name: update.check}, actor)

    def merge_checks(self, git_revision: str, deployment: str, base_review: str | None,
                     updates: dict[str, EvidenceCheck], actor: str) -> dict:
        with self.store.write() as db:
            latest = self.current(db)
            current_id = latest["id"] if latest else None
            if base_review != current_id:
                raise ReviewChanged
            target = latest
            if latest and not self.targets(latest, git_revision, deployment):
                target = next((review for row in db.execute(
                    "SELECT * FROM production_reviews ORDER BY sequence DESC LIMIT 50"
                ) if self.targets(review := self.decode(row), git_revision, deployment)), None)
            checks = {name: EvidenceCheck() for name in CHECKS}
            if target:
                checks.update({name: EvidenceCheck.model_validate(check) for name, check in target["report"]["checks"].items()})
                if target == latest and all(checks.get(name) == check for name, check in updates.items()):
                    return latest
            checks.update(updates)
            review = ProductionReview(git_revision=git_revision, deployment=deployment, checks=checks)
            return self.archive(db, review, actor, latest_id=current_id)

    def archive(self, db, review: ProductionReview, actor: str, *, latest_id: str | None = None) -> dict:
        canonical = ProductionReview(
            git_revision=review.git_revision, deployment=review.deployment,
            checks={name: review.checks[name] for name in ALL_CHECKS if name in review.checks},
        ).model_dump_json()
        digest = sha256(canonical.encode()).hexdigest()
        if latest_id and digest != latest_id:
            # Distinguish a new checklist edit from an identical older snapshot.
            digest = sha256((latest_id + canonical).encode()).hexdigest()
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
