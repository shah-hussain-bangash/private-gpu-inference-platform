"""Emit local health transition events for an approved inference gateway."""

import argparse
import asyncio
import json
import math
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx

from platform_local.incident_journal import IncidentJournal
from platform_local.recovery import status_code
from platform_local.vllm_backend import validated_origin


HealthState = Literal["healthy", "gateway_unavailable", "upstream_unready", "readiness_probe_failed"]


@dataclass
class HealthTransitions:
    failures: int = 2
    recoveries: int = 2
    current: HealthState | None = None
    last_observed: HealthState | None = None
    consecutive: int = 0

    def __post_init__(self):
        if self.failures < 1 or self.recoveries < 1:
            raise ValueError("Set positive failure and recovery thresholds.")

    def observe(self, state: HealthState) -> dict | None:
        self.consecutive = self.consecutive + 1 if state == self.last_observed else 1
        self.last_observed = state
        limit = self.recoveries if state == "healthy" else self.failures
        if state == self.current or self.consecutive < limit:
            return None

        previous = self.current
        self.current = state
        if previous is None and state == "healthy":
            return None
        return {
            "schema_version": 1,
            "event_id": uuid4().hex,
            "event": "recovered" if state == "healthy" else "unhealthy",
            "previous": previous,
            "state": state,
            "consecutive_polls": self.consecutive,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        }


async def poll(client: httpx.AsyncClient) -> HealthState:
    if await status_code(client, "/healthz") != 200:
        return "gateway_unavailable"
    readiness = await status_code(client, "/readyz")
    if readiness == 200:
        return "healthy"
    if readiness == 503:
        return "upstream_unready"
    return "readiness_probe_failed"


async def watch(
    client: httpx.AsyncClient,
    *,
    stop: asyncio.Event,
    emit: Callable[[dict], None],
    interval: float = 2,
    failures: int = 2,
    recoveries: int = 2,
):
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Set a finite positive poll interval.")
    transitions = HealthTransitions(failures=failures, recoveries=recoveries)
    while not stop.is_set():
        event = transitions.observe(await poll(client))
        if event is not None:
            emit(event)
        try:
            async with asyncio.timeout(interval):
                await stop.wait()
        except TimeoutError:
            pass


async def run_cli(args):
    if args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0):
        raise ValueError("Set a finite positive watch duration.")
    journal = IncidentJournal(args.journal) if args.journal is not None else None

    def emit(event):
        if journal is not None:
            journal.record(event)
        print(json.dumps(event), flush=True)

    async with httpx.AsyncClient(
        base_url=validated_origin(args.origin), timeout=5, trust_env=False, follow_redirects=False,
    ) as client:
        try:
            async with asyncio.timeout(args.duration):
                await watch(
                    client, stop=asyncio.Event(), emit=emit,
                    interval=args.interval, failures=args.failures, recoveries=args.recoveries,
                )
        except TimeoutError:
            return


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--interval", type=float, default=2)
    parser.add_argument("--failures", type=int, default=2)
    parser.add_argument("--recoveries", type=int, default=2)
    parser.add_argument("--duration", type=float)
    parser.add_argument("--journal", type=Path)
    try:
        asyncio.run(run_cli(parser.parse_args()))
    except ValueError as error:
        parser.error(str(error))
    except (sqlite3.Error, OSError) as error:
        parser.exit(1, f"Journal error: {error}\n")
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
