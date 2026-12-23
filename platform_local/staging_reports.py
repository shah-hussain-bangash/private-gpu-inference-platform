"""Convert supported staging artifacts into reviewed checklist entries."""

from argparse import Namespace
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json
from math import isfinite
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from platform_local.production_evidence import Deployment, EvidenceCheck, EvidenceHash, GitSHA, TABLES
from rehearsal.production_review import compile_review
from rehearsal.evaluate import parse_threshold
from rehearsal.shared_recovery import MAX_RELATIONS, MAX_ROWS, RESTORE_CHECKS, RESTORE_SCOPE, manifest_digest


ReportKind = Literal["gpu", "canary", "nawa", "restore", "cost"]
REPORT_TYPES = (
    ("gpu", "GPU session + bilingual quality", ("GPU session JSON", "Bilingual quality JSON")),
    ("canary", "Canary failover drill", ("Canary drill JSON",)),
    ("nawa", "Deployed NAWA trace", ("NAWA verification JSON",)),
    ("restore", "PostgreSQL restore and data loss", ("PostgreSQL restore JSON",)),
    ("cost", "Operating cost", ("Billing calculation JSON",)),
)


Criterion = Annotated[str, Field(strict=True, min_length=1, max_length=128)]


class QualityCriteria(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minimum_english: Criterion
    minimum_arabic: Criterion
    minimum_citation: Criterion | None = None
    minimum_extraction: Criterion | None = None
    minimum_abstention: Criterion | None = None

    @model_validator(mode="after")
    def bounded_criteria(self):
        for name, value in self.model_dump().items():
            if value is not None:
                threshold = parse_threshold(value)
                if name in ("minimum_english", "minimum_arabic") and threshold <= 0:
                    raise ValueError("Supply positive English and Arabic criteria.")
        return self


class ReportIntake(BaseModel):
    model_config = ConfigDict(extra="forbid")

    git_revision: GitSHA
    deployment: Deployment
    kind: ReportKind
    base_review: EvidenceHash | None
    reports: Annotated[list[dict], Field(min_length=1, max_length=2)]
    quality_criteria: QualityCriteria | None = None

    @model_validator(mode="after")
    def criteria_for_gpu_only(self):
        if (self.kind == "gpu") != (self.quality_criteria is not None):
            raise ValueError("Supply explicit quality criteria for GPU evidence only.")
        return self


def digest(report):
    return sha256(json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def number(value):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError("Expected a finite nonnegative measurement.")
    return value


def counter(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer count.")
    return value


def measured(report, passed, detail):
    return EvidenceCheck(status="passed" if passed else "failed", detail=detail, sha256=digest(report))


def compile_restore_report(source, intake):
    def require(value):
        if not value:
            raise ValueError("Invalid restore verification report.")

    def hash_value(value):
        require(isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value))
        return value

    require(source.get("git_revision") == intake.git_revision and source.get("deployment") == intake.deployment
            and source.get("environment") == "operator-approved-staging")
    require(type(source.get("schema_version")) is int and source["schema_version"] == 2
            and source.get("scope") == RESTORE_SCOPE
            and source.get("status") in ("verified", "failed"))
    checks = source.get("checks")
    require(isinstance(checks, dict) and set(checks) == set(RESTORE_CHECKS)
            and all(type(value) is bool for value in checks.values()))
    if source["status"] != "verified" or not all(checks.values()):
        return {name: measured(source, False, "PostgreSQL restore verification failed or incomplete.")
                for name in ("State backup and restore", "Recovery time and data loss")}
    row_limit, relation_limit = counter(source["max_rows_per_table"]), counter(source["max_relations"])
    require(1 <= row_limit <= MAX_ROWS and 1 <= relation_limit <= MAX_RELATIONS)
    tables, sequences, release = source.get("table_manifests"), source.get("sequence_manifests"), source.get("release_state")
    require(isinstance(tables, dict) and isinstance(sequences, dict)
            and set(TABLES) <= set(tables) and 1 <= len(tables) + len(sequences) <= relation_limit
            and not set(tables).intersection(sequences))
    for name, value in tables.items():
        require(isinstance(name, str) and bool(name) and isinstance(value, dict) and set(value) == {"rows", "sha256"})
        require(counter(value["rows"]) <= row_limit)
        hash_value(value["sha256"])
    for name, value in sequences.items():
        require(isinstance(name, str) and bool(name) and isinstance(value, dict) and set(value) == {"sha256"})
        hash_value(value["sha256"])
    require(isinstance(release, dict) and set(release) == {"generation", "active", "previous"})
    generation = counter(release["generation"])
    require(isinstance(release["active"], str) and bool(release["active"])
            and (release["previous"] is None or isinstance(release["previous"], str) and bool(release["previous"])))
    restored = source.get("restored")
    require(isinstance(restored, dict) and set(restored) == {"generation", *TABLES})
    summary = {name: counter(value) for name, value in restored.items()}
    require(counter(source["archive_bytes"]) > 0)
    hash_value(source["archive_sha256"])
    original, recovered = hash_value(source["source_manifest_sha256"]), hash_value(source["restored_manifest_sha256"])
    computed = manifest_digest(dict(tables=tables, sequences=sequences, release_state=release))
    passed = (original == recovered == computed and tables["release_state"]["rows"] == 1
              and summary["generation"] == generation and all(summary[name] == tables[name]["rows"] for name in TABLES))
    elapsed, loss = number(source["restore_seconds"]), counter(source["lost_commits"])
    target, maximum_loss = number(source["target_seconds"]), counter(source["max_lost_commits"])
    require(target > 0)
    return {
        "State backup and restore": measured(source, passed, f"Bounded PostgreSQL content restore · release generation {generation}."),
        "Recovery time and data loss": measured(source, passed and elapsed <= target and loss <= maximum_loss,
            f"Restore command {elapsed:g} s · operator-reported loss {loss} commits."),
    }


def compile_reports(intake: ReportIntake):
    if len(intake.reports) != (2 if intake.kind == "gpu" else 1):
        raise ValueError("The selected report type has a different number of source documents.")
    source = intake.reports[0]
    for report in intake.reports:
        if (
            "fixture" in str(report.get("environment", "")).lower()
            or "fixture" in str(report.get("provenance", "")).lower()
            or report.get("environment") == "cpu"
        ):
            raise ValueError("Fixture reports cannot satisfy production checks.")
        if report.get("git_revision", intake.git_revision) != intake.git_revision or (
            report.get("deployment", intake.deployment) != intake.deployment
        ):
            raise ValueError("The report targets a different revision or deployment.")
    if intake.kind == "gpu":
        quality = intake.reports[1]
        result = compile_review(
            Namespace(revision=intake.git_revision, deployment=intake.deployment, dataset="bilingual-holdout-v1",
                      max_p95_first_delta_ms="1500", max_p95_completion_ms="8000", min_throughput="1",
                      **intake.quality_criteria.model_dump()),
            private=(source, digest(source)), quality=(quality, digest(quality)),
        )
        return {name: check for name, check in result.checks.items() if check.status != "pending"}
    if intake.kind == "canary":
        duration = number(source["seconds_from_start"])
        target = number(source["target_seconds"])
        start, stop = counter(source["canary_start_generation"]), counter(source["canary_stop_generation"])
        if counter(source["canary_percent"]) != 5 or not 0 < start < stop or not target:
            raise ValueError("Provide a controlled 5% canary drill with ordered start and stop generations.")
        if not all(type(source[key]) is bool for key in ("saw_interruption", "passed")):
            raise ValueError("Provide explicit drill outcome flags.")
        passed = (source["passed"] and source["saw_interruption"]
                  and counter(source["consecutive_successes"]) >= 3 and duration <= target)
        return {"GPU canary and failover": measured(
            source, passed, f"5% canary · generations {start} to {stop} · {duration:g} s from drill start, target {target:g} s."
        )}
    if intake.kind == "nawa":
        cases = source["cases"]
        if not isinstance(cases, list) or not 1 <= len(cases) <= 128 or type(source["passed"]) is not bool:
            raise ValueError("Provide a bounded deployed NAWA verification report.")
        valid = all(
            row["passed"] is True and row["status"] == 200 and isinstance(row["inference_request_id"], str)
            and bool(re.fullmatch(r"[0-9a-f]{32}", row["inference_request_id"])) for row in cases
        )
        passed = source["passed"] and valid and {row["language"] for row in cases} == {"en", "ar"}
        return {"NAWA document trace": measured(source, passed, f"Reported {len(cases)} deployed NAWA trace checks.")}
    if intake.kind == "restore":
        return compile_restore_report(source, intake)
    currency = source["currency"]
    if not re.fullmatch(r"[A-Z]{3}", currency) or type(source["budget_exceeded"]) is not bool:
        raise ValueError("A currency and budget result are required.")
    start, end = (datetime.fromisoformat(source[key]) for key in ("window_start", "window_end"))
    if start.utcoffset() is None or end.utcoffset() is None or end <= start:
        raise ValueError("Supply an ordered, timezone-aware billing window.")
    total = Decimal(str(source["total_charge"]))
    successes = sum(counter(row["successful_requests"]) for row in source["workloads"])
    charges = [Decimal(str(row["charge"])) for row in source["workloads"]]
    if not charges or not total.is_finite() or any(not charge.is_finite() or charge < 0 for charge in charges) or sum(charges) != total:
        raise ValueError("The billed total must equal the sum of the attributable workload charges.")
    detail = f"{currency} {total * 1000 / successes:.4f} per 1,000 successes." if successes else "No successful requests in the billing window."
    return {"Cost per 1,000 successful requests": measured(source, successes > 0, detail)}
