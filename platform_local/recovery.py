"""Observe a controlled serving outage and measure recovery through the gateway."""

import argparse
import asyncio
import json
import math
import os
import re
import sys
from collections.abc import Callable
from datetime import datetime, timezone

import httpx

from platform_local.benchmark import FIXTURES, sample
from platform_local.vllm_backend import validated_origin


async def status_code(client: httpx.AsyncClient, path: str) -> int | None:
    try:
        return (await client.get(path)).status_code
    except httpx.HTTPError:
        return None


async def observe_recovery(
    client: httpx.AsyncClient,
    *,
    label: str,
    timeout: float,
    interval: float,
    announce: Callable[[str], None] = print,
    on_checkpoint: Callable[[str], None] | None = None,
) -> dict:
    if not math.isfinite(timeout) or not math.isfinite(interval) or not 0 < interval < timeout:
        raise ValueError("Require a finite, positive poll interval shorter than the timeout.")

    loop = asyncio.get_running_loop()
    started = loop.time()
    checkpoints: dict[str, float] = {}
    result = {
        "schema_version": 1,
        "label": label,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "timeout_seconds": timeout,
        "sample_interval_seconds": interval,
        "checkpoint_elapsed_seconds": checkpoints,
        "gateway_unavailable_polls": 0,
        "probe_language": FIXTURES[0][0],
        "baseline_probe_outcome": None,
        "baseline_probe_exact_match": None,
        "recovery_probe_outcome": None,
        "recovery_probe_exact_match": None,
        "recovery_probe_attempts": 0,
        "recovery_probe_outcomes": {},
        "recovery_probe_inexact_completions": 0,
        "deadline_exceeded": False,
        "observed_unready_to_success_seconds": None,
        "status": "baseline_failed",
    }
    outage_observed = None
    pending_probe = None
    deadline = asyncio.timeout_at(started + timeout)

    def mark(name: str) -> float:
        timestamp = loop.time() - started
        checkpoints[name] = round(timestamp, 4)
        if on_checkpoint is not None:
            on_checkpoint(name)
        return timestamp

    try:
        async with deadline:
            if await status_code(client, "/healthz") != 200 or await status_code(client, "/readyz") != 200:
                return result
            pending_probe = "baseline"
            _, outcome, _, _, exact_match = await sample(client, FIXTURES[0])
            pending_probe = None
            result["baseline_probe_outcome"] = outcome
            result["baseline_probe_exact_match"] = exact_match is True if outcome == "completed" else None
            if outcome != "completed" or exact_match is not True:
                return result
            mark("baseline_inference_completed")
            result["status"] = "outage_not_observed"
            announce("Baseline verified. Stop the serving process in the rehearsal environment.")

            while True:
                if await status_code(client, "/healthz") != 200:
                    result["gateway_unavailable_polls"] += 1
                else:
                    readiness = await status_code(client, "/readyz")
                    if readiness == 503 and outage_observed is None:
                        outage_observed = mark("upstream_unready")
                        result["status"] = "recovery_not_observed"
                        announce("Upstream unready observed while the gateway is alive. Restore serving.")
                    elif readiness == 200 and outage_observed is not None:
                        if "upstream_ready_after_outage" not in checkpoints:
                            mark("upstream_ready_after_outage")
                        result["recovery_probe_attempts"] += 1
                        pending_probe = "recovery"
                        _, outcome, _, _, exact_match = await sample(client, FIXTURES[0])
                        pending_probe = None
                        result["recovery_probe_outcome"] = outcome
                        result["recovery_probe_exact_match"] = exact_match is True if outcome == "completed" else None
                        counts = result["recovery_probe_outcomes"]
                        counts[outcome] = counts.get(outcome, 0) + 1
                        if outcome == "completed" and exact_match is not True:
                            result["recovery_probe_inexact_completions"] += 1
                        if outcome == "completed" and exact_match is True:
                            recovered = mark("post_outage_inference_completed")
                            result["observed_unready_to_success_seconds"] = round(recovered - outage_observed, 4)
                            result["status"] = "recovered"
                            return result
                await asyncio.sleep(interval)
    except TimeoutError:
        if not deadline.expired():
            raise
        result["deadline_exceeded"] = True
        if pending_probe is not None:
            result[f"{pending_probe}_probe_outcome"] = "observer_deadline"
            result[f"{pending_probe}_probe_exact_match"] = None
            if pending_probe == "recovery":
                counts = result["recovery_probe_outcomes"]
                counts["observer_deadline"] = counts.get("observer_deadline", 0) + 1
        return result


async def run_cli(args) -> dict:
    origin = validated_origin(args.origin)
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN to the gateway application token.")
    async with httpx.AsyncClient(
        base_url=origin, headers={"Authorization": f"Bearer {token}"},
        timeout=5, trust_env=False, follow_redirects=False,
    ) as client:
        result = await observe_recovery(
            client, label=args.label, timeout=args.timeout, interval=args.interval,
            announce=lambda message: print(message, file=sys.stderr, flush=True),
        )
        if args.capture_id is not None:
            result["declared_capture_id"] = args.capture_id
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--label", required=True)
    parser.add_argument("--capture-id", help="Bind the drill to the private GPU session capture ID.")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--interval", type=float, default=0.5)
    args = parser.parse_args()
    if args.capture_id is not None and not re.fullmatch(r"[0-9a-f]{32}", args.capture_id):
        parser.error("Capture ID must be 32 lowercase hexadecimal characters.")
    try:
        result = asyncio.run(run_cli(args))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    return int(result["status"] != "recovered")


if __name__ == "__main__":
    raise SystemExit(main())
