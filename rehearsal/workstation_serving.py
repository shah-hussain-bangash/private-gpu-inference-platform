"""Bounded real-model load and owned-process restart evidence, without staging claims."""

import argparse
import asyncio
from collections import Counter
from contextlib import AsyncExitStack
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
from time import perf_counter

import httpx

from platform_local.benchmark import sample
from platform_local.recovery import observe_recovery
from platform_local.session import read_gpu
from rehearsal.evaluate import DATASETS, PROMPT_VARIANTS, evaluate, load_dataset
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.loopback import start_server
from rehearsal.quality_decision import load_contract
from rehearsal.workstation_runner import OwnedVllm, artifact_manifest


SOURCE_ROOT = Path(__file__).resolve().parents[1]


def percentile(values, quantile):
    return round(sorted(values)[max(0, math.ceil(quantile * len(values)) - 1)] * 1000, 3) if values else None


async def profile(client, cases, variant, concurrency, requests=30, warmup=3):
    pools = {(language, category): [case for case in cases if case["language"] == language and case["category"] == category]
             for language in ("en", "ar") for category in ("extraction", "citation", "abstention")}
    plan = []
    for index in range(requests):
        language = ("en", "ar")[index % 2]
        category = ("extraction", "citation", "abstention")[(index // 2) % 3]
        pool = pools[(language, category)]
        plan.append(pool[(index // 6) % len(pool)])
    async def one(case):
        return await sample(client, (case["language"], PROMPT_VARIANTS[variant][case["category"]] + case["prompt"], case["expected"]), max_tokens=16)
    warm = [await one(plan[index % len(plan)]) for index in range(warmup)]
    pending = iter(plan)
    async def worker():
        return [await one(case) for case in pending]
    started = perf_counter()
    batches = await asyncio.gather(*(worker() for _ in range(concurrency)))
    elapsed = perf_counter() - started
    results = [row for batch in batches for row in batch]
    completed = [row for row in results if row[1] == "completed"]
    return {"variant": variant, "concurrency": concurrency, "requests": requests,
            "warmup_outcomes": dict(Counter(row[1] for row in warm)), "elapsed_seconds": round(elapsed, 4),
            "outcomes": dict(Counter(row[1] for row in results)), "successful_requests_per_second": round(len(completed) / elapsed, 3),
            "time_to_first_delta_ms": {f"p{int(q*100)}": percentile([row[2] for row in completed], q) for q in (.5, .95, .99)},
            "completion_ms": {f"p{int(q*100)}": percentile([row[3] for row in completed], q) for q in (.5, .95, .99)},
            "exact_matches": sum(row[4] for row in results), "case_ids_in_send_order": [case["id"] for case in plan],
            "load_scope": "Repeated exposed synthetic document questions; task metadata supplied; not independent quality samples."}


async def run(args):
    policy, freeze = load_contract()
    settings = policy["settings"]
    if subprocess.check_output(["git", "status", "--porcelain"], text=True, cwd=SOURCE_ROOT).strip():
        raise ValueError("Commit the source before a recorded serving comparison.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=SOURCE_ROOT).strip()
    report = {"schema_version": 1, "git_revision": revision, "source_sha256": source_fingerprint(SOURCE_ROOT),
        "started_at": datetime.now(timezone.utc).isoformat(), "provenance": "real-local-GPU-synthetic-documents",
        "settings": {**settings, "seed": 0, "generation_config": "vllm", "dtype": "float16"},
        "hardware": subprocess.check_output([shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi",
            "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"], text=True).strip(),
        "vllm_version": subprocess.check_output([str(Path(args.vllm_executable).with_name("python")), "-c",
            "from importlib.metadata import version; print(version('vllm'))"], text=True).strip(),
        "gateway_transport": "separate owned Uvicorn gateway over loopback HTTP",
        "profiles": [], "runs": [], "recovery_trials": [], "declared_local_restart_objective_seconds": 60,
        "phase": "serving-and-exposed-regression", "heldout_status": "pending owner review; not queried",
        "objective_scope": "Engineering rehearsal objective; not an approved production SLO.",
        "not_exercised": ["gateway failover", "database restoration", "GPU node loss", "zone loss", "full service recovery"],
        "cost_comparison": "not performed; no matched attributable managed-endpoint charges available"}
    runtime = OwnedVllm(args.vllm_executable, args.model_dir, args.work_dir, settings)
    samples = []; sample_errors = 0; stop_samples = asyncio.Event()
    try:
        report["model_files"] = await asyncio.to_thread(artifact_manifest, args.model_dir)
        await runtime.start()
        executable = shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi"
        proc = await asyncio.create_subprocess_exec(executable, "--query-gpu=uuid", "--format=csv,noheader", stdout=asyncio.subprocess.PIPE)
        output, _ = await proc.communicate()
        gpu_uuid = output.decode().strip().splitlines()[0]
        report["pre_profile_gpu"] = await read_gpu(executable, gpu_uuid)
        async def monitor():
            nonlocal sample_errors
            while not stop_samples.is_set():
                try:
                    samples.append(await read_gpu(executable, gpu_uuid))
                except (ValueError, OSError):
                    sample_errors += 1
                try:
                    await asyncio.wait_for(stop_samples.wait(), .5)
                except TimeoutError:
                    pass
        token = secrets.token_urlsafe(24)
        async with AsyncExitStack() as stack:
            env = {**__import__("os").environ, "VLLM_ORIGIN": runtime.origin, "VLLM_MODEL": "private-rehearsal",
                   "VLLM_UPSTREAM_TOKEN": "", "LOCAL_GATEWAY_TOKEN": token, "LOCAL_RELEASE_TOKEN": "",
                   "GATEWAY_MAX_CONCURRENT": "2", "GATEWAY_TIMEOUT_SECONDS": "30"}
            gateway, address = await start_server(stack, "platform_local.vllm_backend:create_vllm_app",
                    socket.create_server(("127.0.0.1", 0)), factory=True, environment=env)
            client = await stack.enter_async_context(httpx.AsyncClient(base_url=f"http://127.0.0.1:{address[1]}",
                         headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=40))
            async with asyncio.timeout(20):
                while True:
                    try:
                        if (await client.get("/readyz")).status_code == 200: break
                    except httpx.HTTPError: pass
                    if gateway.returncode is not None: raise RuntimeError("Owned gateway exited while starting.")
                    await asyncio.sleep(.1)
            for variant in (policy["comparison_baseline"], freeze["candidate"]):
                for dataset_key in ("bilingual-v1", "bilingual-holdout-v1", "bilingual-workstation-challenge-v1"):
                    measured_quality = await evaluate(client, label=f"paired-{variant}-{dataset_key}", revision=revision,
                        environment="gpu-model-synthetic", trace=True, max_output_tokens=16,
                        dataset_path=DATASETS[dataset_key], prompt_variant=variant)
                    report["runs"].append(measured_quality)
                    print("quality", variant, dataset_key, measured_quality["by_language"], flush=True)
            _, digest, cases = load_dataset(DATASETS["bilingual-workstation-challenge-v1"])
            report["load_dataset_sha256"] = digest
            task = asyncio.create_task(monitor())
            try:
                for variant in (policy["comparison_baseline"], freeze["candidate"]):
                    for concurrency in (1, 2):
                        measured = await profile(client, cases, variant, concurrency)
                        report["profiles"].append(measured)
                        print(variant, concurrency, measured["outcomes"], measured["completion_ms"], flush=True)
            finally:
                stop_samples.set(); await task
            report["gpu_profile_samples"] = {"sample_count": len(samples), "sample_errors": sample_errors,
                "peak_device_memory_mib": max((row["memory_used_mib"] for row in samples), default=None),
                "peak_device_utilization_percent": max((row["utilization_pct"] for row in samples), default=None),
                "scope": "Device-wide samples, including other applications; not isolated model allocation."}
            for trial in (1, 2):
                baseline, unready = asyncio.Event(), asyncio.Event()
                def checkpoint(name):
                    if name == "baseline_inference_completed": baseline.set()
                    elif name == "upstream_unready": unready.set()
                observer = asyncio.create_task(observe_recovery(client, label=f"owned-vllm-restart-{trial}", timeout=180,
                    interval=.5, on_checkpoint=checkpoint, announce=lambda message: print(message, flush=True)))
                try:
                    await asyncio.wait_for(baseline.wait(), 45)
                    await runtime.stop()
                    await asyncio.wait_for(unready.wait(), 30)
                    await runtime.start()
                    recovery = await observer
                    recovery["gateway_process_remained_alive"] = gateway.returncode is None
                    recovery["local_objective_met"] = (recovery["status"] == "recovered" and recovery["recovery_probe_exact_match"] is True
                        and recovery["observed_unready_to_success_seconds"] <= 60 and gateway.returncode is None)
                    report["recovery_trials"].append(recovery)
                    print("recovery", trial, recovery["observed_unready_to_success_seconds"], flush=True)
                finally:
                    if not observer.done():
                        observer.cancel()
                        try: await observer
                        except asyncio.CancelledError: pass
        report["execution_status"] = "completed"
    except Exception as error:
        report["execution_status"] = "failed"
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        await runtime.stop()
        report["source_unchanged"] = report["source_sha256"] == source_fingerprint(SOURCE_ROOT)
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vllm-executable", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", required=True, type=Path)
    result = asyncio.run(run(parser.parse_args()))
    return int(not result["source_unchanged"])


if __name__ == "__main__":
    raise SystemExit(main())
