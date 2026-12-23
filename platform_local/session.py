"""Capture reproducible benchmark and telemetry evidence without provisioning resources."""

import argparse
import asyncio
import csv
import json
import os
import re
import shutil
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

import httpx

from platform_local.benchmark import run
from platform_local.gpu_query import GpuQueryCleanupError, query_output
from platform_local.vllm_backend import validated_origin


GPU_FIELDS = "name,driver_version,memory.total,memory.used,utilization.gpu"
COMMIT = re.compile(r"[0-9a-f]{40}")
GPU_UUID = re.compile(r"GPU-[0-9a-fA-F-]{36}")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def gpu_row(payload: str) -> dict:
    rows = list(csv.reader(payload.splitlines(), skipinitialspace=True))
    if len(rows) != 1 or len(rows[0]) != 5:
        raise ValueError("Expected one NVIDIA GPU with five telemetry fields.")
    name, driver, total, used, utilization = (field.strip() for field in rows[0])
    try:
        total, used, utilization = int(total), int(used), int(utilization)
    except ValueError as error:
        raise ValueError("The selected GPU does not expose numeric telemetry.") from error
    if not name or not driver or not 0 <= used <= total or total == 0 or not 0 <= utilization <= 100:
        raise ValueError("The selected GPU returned invalid telemetry.")
    return {
        "model": name,
        "driver_version": driver,
        "memory_total_mib": total,
        "memory_used_mib": used,
        "utilization_pct": utilization,
    }


async def read_gpu(executable: str, gpu_uuid: str) -> dict:
    if not GPU_UUID.fullmatch(gpu_uuid):
        raise ValueError("Specify one physical GPU UUID from nvidia-smi.")
    output = await query_output([
        executable, f"--id={gpu_uuid}", f"--query-gpu={GPU_FIELDS}", "--format=csv,noheader,nounits",
    ])
    return gpu_row(output.decode())


def declared_cost(amount: str | None, currency: str | None, basis: str | None) -> dict | None:
    if amount is currency is basis is None:
        return None
    if amount is None or currency is None or basis not in {"actual", "estimate"}:
        raise ValueError("Set amount, currency and basis together.")
    try:
        value = Decimal(amount)
    except InvalidOperation as error:
        raise ValueError("Cost must be a nonnegative decimal amount.") from error
    if not value.is_finite() or value < 0 or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Use a finite nonnegative cost and three uppercase currency letters.")
    return {"amount": str(value), "currency": currency, "basis": basis}


async def capture(
    client: httpx.AsyncClient,
    *,
    label: str,
    revision: str,
    model_revision: str,
    runtime_revision: str,
    requests: int,
    concurrency: int,
    warmup: int,
    gpu_query: Callable[[], Awaitable[dict]] | None,
    cost: dict | None = None,
    managed: bool = False,
) -> dict:
    if not COMMIT.fullmatch(revision) or not model_revision.strip() or not runtime_revision.strip():
        raise ValueError("Provide a full lowercase Git SHA and nonempty model and runtime revisions.")
    if not 2 <= concurrency <= requests <= 1_000 or not 0 <= warmup <= 100:
        raise ValueError("Require 2 <= concurrency <= requests <= 1000 and 0 <= warmup <= 100.")
    if managed and gpu_query:
        raise ValueError("Use separate private-GPU and managed sessions.")
    if cost is not None and gpu_query is None and not managed:
        raise ValueError("Cost requires a private-GPU or managed session.")
    response = await client.get("/readyz")
    if not response.is_success or response.json().get("status") != "upstream-healthy":
        raise ValueError("The gateway must report an upstream-healthy serving path.")

    initial = await gpu_query() if gpu_query else None
    samples = []
    telemetry_errors = 0
    stop = asyncio.Event()

    async def monitor():
        nonlocal telemetry_errors
        while not stop.is_set():
            try:
                async with asyncio.timeout(0.5):
                    await stop.wait()
                return
            except TimeoutError:
                pass
            try:
                sample = await gpu_query()
            except (ValueError, OSError):
                telemetry_errors += 1
                continue
            samples.append(sample)

    async def profile(name, clients):
        timestamp = utc_now()
        result = await run(client, requests, clients, warmup, run_label=name)
        return {"started_at_utc": timestamp, **result}

    started = utc_now()
    task = asyncio.create_task(monitor()) if gpu_query else None
    primary_error = None
    def require_monitor():
        if task is not None and task.done():
            task.result()
            raise RuntimeError('GPU telemetry monitor ended before profiling completed.')
    try:
        require_monitor()
        baseline = await profile("baseline", 1)
        require_monitor()
        concurrent = await profile("concurrent", concurrency)
    except (Exception, asyncio.CancelledError) as error:
        primary_error = error
        raise
    finally:
        stop.set()
        if task is not None:
            caller = asyncio.current_task()
            cancellations = caller.cancelling() if caller else 0
            try:
                await task
            except asyncio.CancelledError:
                if (caller and caller.cancelling() > cancellations) or primary_error is None:
                    raise
            except Exception:
                if primary_error is None:
                    raise
    post_profiles = None
    if initial is not None:
        try:
            post_profiles = await gpu_query()
        except (ValueError, OSError):
            telemetry_errors += 1
    telemetry = None
    if initial is not None:
        telemetry = {
            "device": {key: initial[key] for key in ("model", "driver_version", "memory_total_mib")},
            "sample_count": len(samples),
            "sample_errors": telemetry_errors,
            "observed_peak_utilization_pct": max((s["utilization_pct"] for s in samples), default=None),
            "observed_peak_memory_used_mib": max((s["memory_used_mib"] for s in samples), default=None),
            "pre_profile_snapshot": {key: initial[key] for key in ("memory_used_mib", "utilization_pct")},
            "post_profile_snapshot": (
                {key: post_profiles[key] for key in ("memory_used_mib", "utilization_pct")}
                if post_profiles is not None else None
            ),
        }
    return {
        "schema_version": 1,
        "capture_id": uuid4().hex,
        "label": label,
        "provenance": (
            "operator-declared-managed" if managed else
            "operator-selected-gpu" if initial else "protocol-fixture-no-gpu"
        ),
        "git_revision": revision,
        "declared_model_revision": model_revision,
        "declared_runtime_revision": runtime_revision,
        "started_at_utc": started,
        "finished_at_utc": utc_now(),
        "profiles": [baseline, concurrent],
        "gpu_telemetry": telemetry,
        "declared_session_cost": cost,
    }


async def run_cli(args):
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN to the gateway application token.")
    query = None
    if args.gpu_uuid:
        executable = shutil.which("nvidia-smi")
        if executable is None:
            raise ValueError("nvidia-smi is unavailable. Use --fixture only for synthetic verification.")

        async def query():
            return await read_gpu(executable, args.gpu_uuid)

    cost = declared_cost(args.cost_amount, args.cost_currency, args.cost_basis)
    if args.cost_scope:
        if cost is None or not re.fullmatch(r"[a-z0-9-]{1,64}", args.cost_scope):
            raise ValueError("Cost scope needs a declared amount and a lowercase scope identifier.")
        cost["scope"] = args.cost_scope
    async with httpx.AsyncClient(
        base_url=validated_origin(args.origin), headers={"Authorization": f"Bearer {token}"},
        timeout=30, trust_env=False, follow_redirects=False,
    ) as client:
        return await capture(
            client, label=args.label, revision=args.revision, model_revision=args.model_revision,
            runtime_revision=args.runtime_revision, requests=args.requests,
            concurrency=args.concurrency, warmup=args.warmup, gpu_query=query, cost=cost, managed=args.managed,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", action="store_true")
    mode.add_argument("--gpu-uuid")
    mode.add_argument("--managed", action="store_true")
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    for option in ("label", "revision", "model-revision", "runtime-revision"):
        parser.add_argument(f"--{option}", required=True)
    parser.add_argument("--requests", type=int, default=40)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--warmup", type=int, default=4)
    parser.add_argument("--cost-amount")
    parser.add_argument("--cost-currency")
    parser.add_argument("--cost-basis", choices=("actual", "estimate"))
    parser.add_argument("--cost-scope")
    args = parser.parse_args()
    try:
        report = asyncio.run(run_cli(args))
    except (GpuQueryCleanupError, ValueError, httpx.HTTPError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return int(any(
        p["outcomes"].get("completed", 0) != p["requests"] for p in report["profiles"]
    ))


if __name__ == "__main__":
    raise SystemExit(main())
