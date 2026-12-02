"""Persist local health events and record operator acknowledgement."""

import argparse
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


EVENT_ID = re.compile(r"[0-9a-f]{32}")
OPERATOR = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,63}")


class IncidentJournal:
    def __init__(self, path: Path, *, create: bool = True):
        self.path = Path(path)
        if create:
            try:
                descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(descriptor)
        elif not self.path.is_file():
            raise ValueError("Incident journal does not exist.")
        with closing(self.connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS health_events (
                    sequence INTEGER PRIMARY KEY,
                    event_id TEXT NOT NULL UNIQUE,
                    event_type TEXT NOT NULL CHECK (event_type IN ('unhealthy', 'recovered')),
                    payload TEXT NOT NULL,
                    acknowledged_by TEXT,
                    acknowledged_at_utc TEXT
                )
            """)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=2)
        connection.row_factory = sqlite3.Row
        return connection

    def record(self, event: dict) -> None:
        event_id = event.get("event_id", "")
        event_type = event.get("event")
        if not isinstance(event_id, str) or not EVENT_ID.fullmatch(event_id):
            raise ValueError("Expected a health event with a valid event ID.")
        if event_type not in {"unhealthy", "recovered"}:
            raise ValueError("Expected an unhealthy or recovered event.")
        approved = {key: event[key] for key in (
            "schema_version", "event_id", "event", "previous", "state", "consecutive_polls", "observed_at_utc",
        )}
        payload = json.dumps(approved, sort_keys=True)
        with closing(self.connect()) as connection, connection:
            inserted = connection.execute(
                """INSERT INTO health_events (event_id, event_type, payload) VALUES (?, ?, ?)
                   ON CONFLICT (event_id) DO NOTHING""",
                (event_id, event_type, payload),
            )
            if inserted.rowcount == 0:
                existing = connection.execute(
                    "SELECT payload FROM health_events WHERE event_id = ?", (event_id,),
                ).fetchone()
                if existing is None or existing["payload"] != payload:
                    raise ValueError("Event ID already exists with different content.")

    def acknowledge(self, event_id: str, operator: str) -> dict:
        if not EVENT_ID.fullmatch(event_id):
            raise ValueError("Use the event ID listed in the incident journal.")
        if not OPERATOR.fullmatch(operator):
            raise ValueError("Use a short operator label containing letters, numbers or ._@-.")
        with closing(self.connect()) as connection, connection:
            connection.execute(
                """UPDATE health_events SET acknowledged_by = ?, acknowledged_at_utc = ?
                   WHERE event_id = ? AND event_type = 'unhealthy' AND acknowledged_by IS NULL""",
                (operator, datetime.now(timezone.utc).isoformat(), event_id),
            )
            row = connection.execute(
                "SELECT * FROM health_events WHERE event_id = ?", (event_id,),
            ).fetchone()
            if row is None or row["event_type"] != "unhealthy":
                raise ValueError("Acknowledgement requires an existing unhealthy event.")
            if row["acknowledged_by"] != operator:
                raise ValueError("This event has already been acknowledged by another operator.")
            return self.entry(row)

    def entries(self, limit: int = 20) -> list[dict]:
        if not 1 <= limit <= 1_000:
            raise ValueError("Set a journal limit between 1 and 1000.")
        with closing(self.connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM health_events ORDER BY sequence DESC LIMIT ?", (limit,),
            ).fetchall()
        return [self.entry(row) for row in rows]

    @staticmethod
    def entry(row):
        return {
            **json.loads(row["payload"]),
            "acknowledged_by": row["acknowledged_by"],
            "acknowledged_at_utc": row["acknowledged_at_utc"],
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", required=True, type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--limit", type=int, default=20)
    acknowledgement = commands.add_parser("ack")
    acknowledgement.add_argument("event_id")
    acknowledgement.add_argument("--operator", required=True)
    args = parser.parse_args()
    try:
        journal = IncidentJournal(args.journal, create=False)
        result = journal.entries(args.limit) if args.action == "list" else journal.acknowledge(
            args.event_id, args.operator,
        )
    except (sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Journal error: {error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
