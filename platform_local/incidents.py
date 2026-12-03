"""Observe service signals and preserve acknowledgement and recovery in SQLite."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import closing
from dataclasses import dataclass
from time import time
from uuid import uuid4

import httpx

from platform_local.alert_delivery import AlertOutbox
from platform_local.operations_store import OperationsStore, timestamp


LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Alert:
    severity: str
    summary: str
    detail: str


class IncidentStore:
    def __init__(self, operations: OperationsStore, alerts: AlertOutbox | None = None):
        self.store = operations.store
        self.alerts = alerts
        with self.store.write() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS operation_incidents (
                    id TEXT PRIMARY KEY, signal TEXT NOT NULL, severity TEXT NOT NULL,
                    summary TEXT NOT NULL, detail TEXT NOT NULL, opened_at REAL NOT NULL,
                    acknowledged_at REAL, acknowledged_by TEXT, resolved_at REAL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS operation_incident_open_signal
                    ON operation_incidents(signal) WHERE resolved_at IS NULL;
            """)

    @staticmethod
    def decode(row) -> dict:
        incident = dict(row)
        for key in ("opened_at", "acknowledged_at", "resolved_at"):
            if incident[key] is not None:
                incident[key] = timestamp(incident[key])
        return incident

    def update(self, changes: dict[str, Alert | None]) -> None:
        if not changes:
            return
        now = time()
        with self.store.write() as db:
            for signal, alert in changes.items():
                current = None
                if self.alerts:
                    current = db.execute(
                        "SELECT id, severity FROM operation_incidents WHERE signal = ? AND resolved_at IS NULL",
                        (signal,),
                    ).fetchone()
                if alert is None:
                    db.execute(
                        "UPDATE operation_incidents SET resolved_at = ? WHERE signal = ? AND resolved_at IS NULL",
                        (now, signal),
                    )
                    if self.alerts and current:
                        self.alerts.enqueue(db, current["id"], "resolved", signal, current["severity"], now)
                    continue
                incident_id = uuid4().hex
                db.execute(
                    """INSERT INTO operation_incidents(id, signal, severity, summary, detail, opened_at)
                       VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(signal) WHERE resolved_at IS NULL DO UPDATE SET
                       detail = excluded.detail, severity = excluded.severity""",
                    (incident_id, signal, alert.severity, alert.summary, alert.detail, now),
                )
                if self.alerts and current is None:
                    self.alerts.enqueue(db, incident_id, "opened", signal, alert.severity, now)
            db.execute(
                """DELETE FROM operation_incidents WHERE resolved_at IS NOT NULL AND id NOT IN (
                       SELECT id FROM operation_incidents WHERE resolved_at IS NOT NULL
                       ORDER BY resolved_at DESC, id DESC LIMIT 250
                   )"""
            )

    def acknowledge(self, incident_id: str, operator: str) -> dict | None:
        with self.store.write() as db:
            db.execute(
                """UPDATE operation_incidents SET acknowledged_at = ?, acknowledged_by = ?
                   WHERE id = ? AND acknowledged_at IS NULL AND resolved_at IS NULL""",
                (time(), operator, incident_id),
            )
            row = db.execute("SELECT * FROM operation_incidents WHERE id = ?", (incident_id,)).fetchone()
        return self.decode(row) if row else None

    def list(self, limit: int = 40) -> dict:
        with closing(self.store.connect()) as db, db:
            db.execute("BEGIN")
            opened = db.execute(
                "SELECT COUNT(*) AS count FROM operation_incidents WHERE resolved_at IS NULL"
            ).fetchone()["count"]
            rows = db.execute(
                """SELECT * FROM operation_incidents
                   ORDER BY resolved_at IS NOT NULL ASC, opened_at DESC, id DESC LIMIT ?""", (limit,),
            ).fetchall()
        return {"open_count": opened, "incidents": [self.decode(row) for row in rows]}


class OperationsMonitor:
    def __init__(
        self, operations: OperationsStore, incidents: IncidentStore,
        readiness: Callable[[str], Awaitable[bool]], *, target_success: float,
        target_p95_ms: int, interval_seconds: float, min_samples: int = 10,
    ):
        self.operations = operations
        self.incidents = incidents
        self.readiness = readiness
        self.target_success = target_success
        self.target_p95_ms = target_p95_ms
        self.interval_seconds = interval_seconds
        self.min_samples = min_samples
        self.previous: dict[str, bool] = {}

    async def sample(self) -> None:
        state = await asyncio.to_thread(self.operations.store.status)
        try:
            ready = await asyncio.wait_for(self.readiness(state["active"]), timeout=3)
        except (httpx.HTTPError, TimeoutError):
            ready = False
        recent = await asyncio.to_thread(self.operations.telemetry, 5)
        current = await asyncio.to_thread(self.operations.store.status)
        signals: dict[str, Alert | None] = {}
        if current["active"] == state["active"] and current["generation"] == state["generation"]:
            signals["serving_readiness"] = None if ready else Alert(
                "critical", "Serving endpoint unavailable", "Active revision " + state["active"] + " failed readiness.",
            )
        total = recent["request_count"]
        if total >= self.min_samples and not recent["retention_may_truncate_window"]:
            success = 100 * recent["completed_count"] / total
            signals["request_success"] = None if success >= self.target_success else Alert(
                "warning", "Inference success below target", f"{success:.2f}% across {total} requests in the last 5 minutes.",
            )
            p95 = recent["p95_gateway_duration_ms"]
            if p95 is not None and recent["completed_count"] >= self.min_samples:
                signals["gateway_latency"] = None if p95 <= self.target_p95_ms else Alert(
                    "warning", "Inference latency above target", f"p95 {p95:.1f} ms in the last 5 minutes.",
                )
        current_sample = {key: alert is not None for key, alert in signals.items()}
        stable = {key: alert for key, alert in signals.items() if self.previous.get(key) == current_sample[key]}
        await asyncio.to_thread(self.incidents.update, stable)
        self.previous = current_sample

    async def run(self) -> None:
        while True:
            try:
                await self.sample()
            except Exception as error:
                LOG.warning("operations monitoring sample failed (%s)", type(error).__name__)
                self.previous.clear()
            await asyncio.sleep(self.interval_seconds)
