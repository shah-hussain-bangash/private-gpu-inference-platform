"""Deliver incident transitions to a configured HTTPS receiver through a durable outbox."""

import asyncio
from contextlib import closing
from hashlib import sha256
import json
import logging
import os
import sqlite3
from time import time
from urllib.parse import urlsplit

import httpx

from platform_local.release_store import ReleaseStore
from platform_local.shared_state import SharedStateUnavailable


LOG = logging.getLogger(__name__)


class AlertOutbox:
    def __init__(self, store: ReleaseStore, url: str, token: str):
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.query or parsed.fragment):
            raise ValueError("Use a fixed HTTPS alert receiver URL without URL credentials or query parameters.")
        if not token or not token.isascii() or any(ch.isspace() for ch in token):
            raise ValueError("Set the alert receiver token through the approved secret mechanism.")
        self.store = store
        self.url = url
        self.token = token
        self.receiver = sha256(url.encode()).hexdigest()
        with store.write() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS operation_alert_outbox (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE NOT NULL,
                    incident_id TEXT NOT NULL, receiver TEXT NOT NULL, event TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    next_attempt REAL NOT NULL, state TEXT NOT NULL DEFAULT 'pending', last_status INTEGER
                );
                CREATE INDEX IF NOT EXISTS pending_alerts
                    ON operation_alert_outbox(receiver, state, next_attempt, seq);
            """)

    @classmethod
    def from_env(cls, store: ReleaseStore):
        url = os.environ.get("PLATFORM_ALERT_WEBHOOK_URL")
        token = os.environ.get("PLATFORM_ALERT_WEBHOOK_TOKEN")
        if url is None and token is None:
            return None
        if not url or not token:
            raise ValueError("Configure both PLATFORM_ALERT_WEBHOOK_URL and PLATFORM_ALERT_WEBHOOK_TOKEN.")
        return cls(store, url, token)

    def enqueue(self, db, incident_id: str, transition: str, signal: str, severity: str, now: float) -> None:
        event_id = f"{incident_id}:{transition}"
        payload = {"event_id": event_id, "incident_id": incident_id, "transition": transition,
                   "signal": signal, "severity": severity, "occurred_at_epoch": now}
        db.execute(
            "INSERT INTO operation_alert_outbox(event_id, incident_id, receiver, event, next_attempt) VALUES (?, ?, ?, ?, ?)",
            (event_id, incident_id, self.receiver, json.dumps(payload), now),
        )

    def _next(self, now: float):
        with self.store.write() as db:
            job = db.execute("""
                SELECT seq, event, event_id, attempts FROM operation_alert_outbox AS candidate
                WHERE candidate.receiver = ? AND candidate.state = 'pending' AND candidate.next_attempt <= ?
                  AND NOT EXISTS (
                    SELECT 1 FROM operation_alert_outbox AS previous
                    WHERE previous.receiver = candidate.receiver AND previous.incident_id = candidate.incident_id
                        AND previous.seq < candidate.seq
                        AND previous.state = 'pending'
                  )
                ORDER BY candidate.seq LIMIT 1
            """, (self.receiver, now)).fetchone()
            if job is None:
                return None
            claim = now + 20
            db.execute("UPDATE operation_alert_outbox SET next_attempt = ? WHERE seq = ?", (claim, job["seq"]))
            return {**dict(job), "claim": claim}

    def _receipt(self, seq: int, attempts: int, status: int | None, now: float, claim: float) -> None:
        delivered = status is not None and 200 <= status < 300
        permanent = status is not None and 400 <= status < 500 and status not in (408, 429)
        state = "delivered" if delivered else "failed" if permanent or attempts >= 6 else "pending"
        with self.store.write() as db:
            db.execute(
                "UPDATE operation_alert_outbox SET attempts = ?, state = ?, last_status = ?, next_attempt = ? WHERE seq = ? AND next_attempt = ?",
                (attempts, state, status, now + min(300, 5 * 2 ** (attempts - 1)), seq, claim),
            )
            db.execute("""
                DELETE FROM operation_alert_outbox WHERE state != 'pending' AND seq NOT IN (
                    SELECT seq FROM operation_alert_outbox WHERE state != 'pending' ORDER BY seq DESC LIMIT 250
                )
            """)

    def summary(self) -> dict:
        with closing(self.store.connect()) as db:
            rows = db.execute(
                "SELECT state, COUNT(*) AS count FROM operation_alert_outbox WHERE receiver = ? GROUP BY state",
                (self.receiver,),
            ).fetchall()
            retained = db.execute(
                "SELECT count(*) AS count FROM operation_alert_outbox WHERE receiver != ? AND state = 'pending'",
                (self.receiver,),
            ).fetchone()["count"]
        return {"enabled": True, "pending_prior_receiver": retained, **{row["state"]: row["count"] for row in rows}}

    async def dispatch_one(self, client: httpx.AsyncClient, *, now: float | None = None) -> bool:
        tick = time() if now is None else now
        job = await asyncio.to_thread(self._next, tick)
        if job is None:
            return False
        status = None
        try:
            async with client.stream("POST", self.url, json=json.loads(job["event"]), headers={
                "Authorization": f"Bearer {self.token}",
                "Idempotency-Key": job["event_id"],
            }) as response:
                status = response.status_code
        except httpx.HTTPError:
            pass
        await asyncio.to_thread(self._receipt, job["seq"], job["attempts"] + 1, status, tick, job["claim"])
        return True

    async def run(self) -> None:
        async with httpx.AsyncClient(timeout=5, trust_env=False, follow_redirects=False) as client:
            while True:
                try:
                    sent = await self.dispatch_one(client)
                except (sqlite3.OperationalError, SharedStateUnavailable):
                    LOG.warning("Alert outbox storage temporarily unavailable")
                    sent = False
                await asyncio.sleep(.25 if sent else 3)
