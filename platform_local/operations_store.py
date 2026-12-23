"""Bounded, payload-free inference telemetry and synthetic benchmark evidence."""

import json
import math
from collections import Counter
from contextlib import closing

from datetime import datetime, timezone
from time import time
from typing import Literal, TypedDict

from platform_local.gateway import Observation
from platform_local.operations_migrations import migrate_operations
from platform_local.release_store import ReleaseStore
from platform_local.service_metrics import encode, increments


MAX_OBSERVATIONS = 50_000
MAX_REPORTS = 250


class TrafficBucket(TypedDict):
    start: str
    completed: int
    unsuccessful: int


def timestamp(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="seconds")


def percentile95(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sorted(values)[math.ceil(len(values) * .95) - 1], 1)


class OperationsStore:
    def __init__(self, release_store: ReleaseStore):
        self.store = release_store
        with self.store.write() as db:
            migrate_operations(db, self.store.operation_columns)

    def observe(self, observation: Observation, *, now: float | None = None) -> None:
        captured = time() if now is None else now
        with self.store.write() as db:
            saved = db.execute(
                """INSERT INTO inference_observations
                   (captured, request_id, revision, outcome, streaming, duration_ms, first_delta_ms, workload, canary_generation)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(request_id) DO NOTHING RETURNING seq""",
                (captured, observation.request_id, observation.revision, observation.outcome,
                 int(observation.streaming), observation.duration_ms, observation.first_delta_ms, observation.workload,
                 observation.canary_generation),
            ).fetchone()
            if saved:
                for (metric, label), value in increments(
                    observation.outcome, observation.duration_ms, observation.first_delta_ms, observation.usage,
                ).items():
                    db.execute("""INSERT INTO service_metric_totals VALUES (?, ?, ?)
                        ON CONFLICT(metric, label) DO UPDATE SET value = service_metric_totals.value + excluded.value""",
                        (metric, label, value))
            if saved and saved["seq"] > MAX_OBSERVATIONS:
                db.execute("DELETE FROM inference_observations WHERE seq <= ?", (saved["seq"] - MAX_OBSERVATIONS,))

    def cumulative_metrics(self) -> str:
        with closing(self.store.connect()) as db:
            values = {(row["metric"], row["label"]): row["value"]
                      for row in db.execute("SELECT * FROM service_metric_totals")}
        return encode(values)

    def request_receipt(self, request_id: str) -> dict | None:
        """Trusted application adapter only; expose no payload or new public route."""
        with closing(self.store.connect()) as db:
            row = db.execute('SELECT request_id, revision, outcome, workload FROM inference_observations '
                             'WHERE request_id = ?', (request_id,)).fetchone()
        return dict(row) if row else None

    def telemetry(self, minutes: int, *, now: float | None = None) -> dict:
        end = time() if now is None else now
        start = end - minutes * 60
        with closing(self.store.connect()) as db, db:
            self.store.begin_snapshot(db)
            oldest = db.execute("SELECT seq, captured FROM inference_observations ORDER BY seq LIMIT 1").fetchone()
            rows = db.execute(
                """SELECT * FROM inference_observations WHERE captured >= ? AND captured <= ?
                   ORDER BY captured, seq""", (start, end),
            ).fetchall()
        counts = Counter(row["outcome"] for row in rows)
        completed = counts["completed"]
        successful = [row for row in rows if row["outcome"] == "completed"]
        bucket_seconds = minutes * 5
        buckets: list[TrafficBucket] = [{"start": timestamp(start + index * bucket_seconds), "completed": 0, "unsuccessful": 0}
                   for index in range(12)]
        for row in rows:
            index = min(int((row["captured"] - start) / bucket_seconds), 11)
            key: Literal["completed", "unsuccessful"] = "completed" if row["outcome"] == "completed" else "unsuccessful"
            buckets[index][key] += 1
        return {
            "window_minutes": minutes,
            "window_ends_at": timestamp(end),
            "retention_may_truncate_window": bool(oldest and oldest["seq"] > 1 and oldest["captured"] > start),
            "request_count": len(rows),
            "completed_count": completed,
            "success_percent": round(100 * completed / len(rows), 2) if rows else None,
            "requests_per_second": round(len(rows) / (minutes * 60), 4),
            "p95_gateway_duration_ms": percentile95([row["duration_ms"] for row in successful]),
            "p95_first_delta_ms": percentile95([
                row["first_delta_ms"] for row in successful if row["first_delta_ms"] is not None
            ]),
            "by_outcome": dict(counts),
            "by_revision": dict(Counter(row["revision"] or "unassigned" for row in rows)),
            "by_workload": dict(Counter(row["workload"] for row in rows if row["workload"])),
            "traffic": buckets,
        }

    def recent_requests(
        self, *, minutes: int, limit: int, outcome: str | None, request_id: str | None,
    ) -> list[dict]:
        cutoff = time() - minutes * 60
        with closing(self.store.connect()) as db:
            rows = db.execute(
                """SELECT captured, request_id, revision, outcome, streaming, duration_ms, first_delta_ms, workload
                   FROM inference_observations
                   WHERE captured >= ? AND (? IS NULL OR outcome = ?) AND (? IS NULL OR request_id = ?)
                   ORDER BY captured DESC, seq DESC LIMIT ?""",
                (cutoff, outcome, outcome, request_id, request_id, limit),
            ).fetchall()
        return [
            {
                "request_id": row["request_id"], "revision": row["revision"], "outcome": row["outcome"],
                "streaming": bool(row["streaming"]), "captured_at": timestamp(row["captured"]),
                "workload": row["workload"],
                "duration_ms": round(row["duration_ms"], 1),
                "first_delta_ms": round(row["first_delta_ms"], 1) if row["first_delta_ms"] is not None else None,
            } for row in rows
        ]

    def save_benchmark(self, report: dict) -> dict:
        with self.store.write() as db:
            saved = db.execute(
                "INSERT INTO benchmark_reports(id, captured, report) VALUES (?, ?, ?) RETURNING seq",
                (report["id"], time(), json.dumps(report, allow_nan=False)),
            ).fetchone()
            db.execute("DELETE FROM benchmark_reports WHERE seq <= ?", (saved["seq"] - MAX_REPORTS,))
        return report

    def benchmarks(self, limit: int) -> list[dict]:
        with closing(self.store.connect()) as db:
            rows = db.execute("SELECT report FROM benchmark_reports ORDER BY seq DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(row["report"]) for row in rows]

    def benchmark(self, report_id: str) -> dict | None:
        with closing(self.store.connect()) as db:
            row = db.execute("SELECT report FROM benchmark_reports WHERE id = ?", (report_id,)).fetchone()
        return json.loads(row["report"]) if row else None
