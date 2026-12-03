"""Convert supported staging artifacts into reviewed checklist entries."""

from argparse import Namespace
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json
from math import isfinite
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from platform_local.production_evidence import Deployment, EvidenceCheck, EvidenceHash, GitSHA
from rehearsal.production_review import compile_review


ReportKind = Literal["gpu", "canary", "nawa", "restore", "cost"]
REPORT_TYPES = (
    ("gpu", "GPU session + bilingual quality", ("GPU session JSON", "Bilingual quality JSON")),
    ("canary", "Canary failover drill", ("Canary drill JSON",)),
    ("nawa", "Deployed NAWA trace", ("NAWA verification JSON",)),
    ("restore", "PostgreSQL restore and data loss", ("PostgreSQL restore JSON",)),
    ("cost", "Operating cost", ("Billing calculation JSON",)),
)


class ReportIntake(BaseModel):
    model_config = ConfigDict(extra="forbid")

    git_revision: GitSHA
    deployment: Deployment
    kind: ReportKind
    base_review: EvidenceHash | None
    reports: Annotated[list[dict], Field(min_length=1, max_length=2)]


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
                      max_p95_first_delta_ms="1500", max_p95_completion_ms="8000", min_throughput="1"),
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
        elapsed, loss = number(source["restore_seconds"]), counter(source["lost_commits"])
        target, maximum_loss = number(source["target_seconds"]), counter(source["max_lost_commits"])
        if not target or not re.fullmatch(r"[0-9a-f]{64}", source["archive_sha256"]):
            raise ValueError("The restore report must identify its archive and recovery target.")
        restored = source["restored"]
        generation = counter(restored["generation"])
        passed = counter(restored["release_state"]) == 1
        return {
            "State backup and restore": measured(source, passed, f"Isolated restore · release generation {generation}."),
            "Recovery time and data loss": measured(source, passed and elapsed <= target and loss <= maximum_loss,
                                                    f"Restore {elapsed:g} s · {loss} lost commits."),
        }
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
