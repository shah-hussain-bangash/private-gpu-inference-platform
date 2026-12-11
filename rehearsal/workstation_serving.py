"""Bounded real-model load and owned-process restart evidence, without staging claims."""

import argparse
import asyncio
from collections import Counter
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import datetime, timezone
import math
from pathlib import Path
import re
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
from rehearsal.report_store import checked_output, write_report
from rehearsal.workstation_metadata import capture_metadata
from rehearsal.workstation_runner import OwnedVllm, artifact_manifest


SOURCE_ROOT = Path(__file__).resolve().parents[1]
PHYSICAL_GPU_UUID = re.compile(r'GPU-[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}')


async def query_gpu_uuid(executable):
    output = await asyncio.to_thread(capture_metadata,
        [executable, '--query-gpu=uuid', '--format=csv,noheader'])
    rows = output.splitlines()
    if len(rows) != 1 or not PHYSICAL_GPU_UUID.fullmatch(rows[0].strip()):
        raise ValueError('Serving evidence requires exactly one visible physical GPU UUID.')
    return rows[0].strip()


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
    destination = checked_output(args.output, SOURCE_ROOT)
    policy, freeze = load_contract()
    settings = policy["settings"]
    if subprocess.check_output(["git", "status", "--porcelain"], text=True, cwd=SOURCE_ROOT).strip():
        raise ValueError("Commit the source before a recorded serving comparison.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=SOURCE_ROOT).strip()
    report = {"schema_version": 1, "git_revision": revision, "source_sha256": source_fingerprint(SOURCE_ROOT),
        "started_at": datetime.now(timezone.utc).isoformat(), "provenance": "real-local-GPU-synthetic-documents",
        "settings": {**settings, "seed": 0, "generation_config": "vllm", "dtype": "float16"},
        "gateway_transport": "separate owned Uvicorn gateway over loopback HTTP",
        "profiles": [], "runs": [], "recovery_trials": [], "declared_local_restart_objective_seconds": 60,
        "phase": "serving-and-exposed-regression", "heldout_status": "pending owner review; not queried",
        "objective_scope": "Engineering rehearsal objective; not an approved production SLO.",
        "not_exercised": ["gateway failover", "database restoration", "GPU node loss", "zone loss", "full service recovery"],
        "cost_comparison": "not performed; no matched attributable managed-endpoint charges available",
        "execution_status":"running", "measurement_status":"not-started", "report_stage":"pre-start"}
    runtime, pending_error = None, None
    failures = {}
    recorded_errors = []
    step = 'report-preflight'
    def remember(phase,error, *, finalization=False):
        nonlocal pending_error
        if any(error is recorded for recorded in recorded_errors):
            return
        recorded_errors.append(error)
        if finalization or (pending_error is not None and error is not pending_error):
            failures[phase] = {'type':type(error).__name__}
        if pending_error is None:
            report['failure'] = {'type':type(error).__name__,'step':phase}
            pending_error = error
        elif isinstance(error,asyncio.CancelledError):
            pending_error = error
        report['execution_status'] = 'cancelled' if isinstance(pending_error,asyncio.CancelledError) else 'failed'
    @asynccontextmanager
    async def retain_body_failure():
        nonlocal step
        try:
            yield
        except (Exception,asyncio.CancelledError) as error:
            remember(step,error)
            raise
        finally:
            step = 'gateway-cleanup'
    samples = []; sample_errors = 0; stop_samples = asyncio.Event()
    monitor_started = False
    try:
        write_report(destination,report)
        step = 'source-recheck'
        if report['source_sha256'] != source_fingerprint(SOURCE_ROOT):
            raise ValueError('Source changed during report preflight; runtime startup blocked.')
        step = 'hardware-capture'
        report['hardware'] = capture_metadata([shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi",
            "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"])
        step = 'runtime-version'
        report['vllm_version'] = capture_metadata([str(Path(args.vllm_executable).with_name("python")), "-c",
            "from importlib.metadata import version; print(version('vllm'))"])
        step = 'runtime-construction'
        runtime = OwnedVllm(args.vllm_executable, args.model_dir, args.work_dir, settings)
        step = 'artifact-preflight'
        report["model_files"] = await asyncio.to_thread(artifact_manifest, args.model_dir)
        step = 'model-startup'
        await runtime.start()
        step = 'gpu-inventory'
        executable = shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi"
        gpu_uuid = await query_gpu_uuid(executable)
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
        step = 'gateway-startup'
        async with AsyncExitStack() as stack, retain_body_failure():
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
                    step = 'quality-evaluation'
                    report['measurement_status'] = 'running'
                    report['report_stage'] = 'in-progress'
                    report['active_measurement'] = {'stage':'quality','variant':variant,'dataset':dataset_key}
                    measured_quality = await evaluate(client, label=f"paired-{variant}-{dataset_key}", revision=revision,
                        environment="gpu-model-synthetic", trace=True, max_output_tokens=16,
                        dataset_path=DATASETS[dataset_key], prompt_variant=variant)
                    report["runs"].append(measured_quality)
                    report.pop('active_measurement',None)
                    step = 'quality-checkpoint'
                    write_report(destination,report)
                    print("quality", variant, dataset_key, measured_quality["by_language"], flush=True)
            step = 'load-dataset'
            _, digest, cases = load_dataset(DATASETS["bilingual-workstation-challenge-v1"])
            report["load_dataset_sha256"] = digest
            task = asyncio.create_task(monitor())
            monitor_started = True
            try:
                for variant in (policy["comparison_baseline"], freeze["candidate"]):
                    for concurrency in (1, 2):
                        if task.done():
                            step = 'gpu-monitor'
                            task.result()
                            raise RuntimeError('GPU telemetry monitor ended before load profiling completed.')
                        step = 'load-profile'
                        report['active_measurement'] = {'stage':'load','variant':variant,'concurrency':concurrency}
                        measured = await profile(client, cases, variant, concurrency)
                        report["profiles"].append(measured)
                        report.pop('active_measurement',None)
                        step = 'load-checkpoint'
                        write_report(destination,report)
                        print(variant, concurrency, measured["outcomes"], measured["completion_ms"], flush=True)
            except (Exception,asyncio.CancelledError) as error:
                remember(step,error)
                raise
            finally:
                stop_samples.set()
                try:
                    await task
                except (Exception,asyncio.CancelledError) as error:
                    remember('gpu_monitor_cleanup',error,finalization=True)
                    raise
            for trial in (1, 2):
                report['active_measurement'] = {'stage':'inference-restart','trial':trial}
                baseline, unready = asyncio.Event(), asyncio.Event()
                def checkpoint(name):
                    if name == "baseline_inference_completed": baseline.set()
                    elif name == "upstream_unready": unready.set()
                observer = asyncio.create_task(observe_recovery(client, label=f"owned-vllm-restart-{trial}", timeout=180,
                    interval=.5, on_checkpoint=checkpoint, announce=lambda message: print(message, flush=True)))
                observer_waited = False
                try:
                    step = 'recovery-baseline'
                    await asyncio.wait_for(baseline.wait(), 45)
                    step = 'recovery-stop'
                    await runtime.stop()
                    step = 'recovery-unready'
                    await asyncio.wait_for(unready.wait(), 30)
                    step = 'recovery-restart'
                    await runtime.start()
                    step = 'recovery-observer'
                    observer_waited = True
                    recovery = await observer
                    recovery["gateway_process_remained_alive"] = gateway.returncode is None
                    recovery["local_objective_met"] = (recovery["status"] == "recovered" and recovery["recovery_probe_exact_match"] is True
                        and recovery["observed_unready_to_success_seconds"] <= 60 and gateway.returncode is None)
                    report["recovery_trials"].append(recovery)
                    report.pop('active_measurement',None)
                    step = 'recovery-checkpoint'
                    write_report(destination,report)
                    print("recovery", trial, recovery["observed_unready_to_success_seconds"], flush=True)
                except (Exception,asyncio.CancelledError) as error:
                    remember(step,error)
                    raise
                finally:
                    if not observer_waited:
                        caller = asyncio.current_task()
                        cancellations = caller.cancelling()
                        if not observer.done():
                            observer.cancel()
                        try:
                            await observer
                        except asyncio.CancelledError as error:
                            if caller.cancelling() > cancellations:
                                remember('recovery_observer_cleanup',error,finalization=True)
                                raise
                            # Expected cancellation of our unfinished observer, not of this caller.
                        except Exception as error:
                            remember('recovery_observer_cleanup',error,finalization=True)
                            raise
            report['measurement_status'] = 'completed'
        report["execution_status"] = "completed"
    except (Exception,asyncio.CancelledError) as error:
        remember(step,error,finalization=step == 'gateway-cleanup')
        if report['measurement_status'] == 'running':
            report['measurement_status'] = report['execution_status']
    finally:
        if runtime is not None:
            try:
                await runtime.stop()
            except (Exception,asyncio.CancelledError) as error:
                remember('runtime_stop',error,finalization=True)
        try:
            report['source_unchanged'] = report['source_sha256'] == source_fingerprint(SOURCE_ROOT)
        except Exception as error:
            report['source_unchanged'] = False
            remember('source_fingerprint',error,finalization=True)
        if monitor_started:
            try:
                report['gpu_profile_samples'] = {'sample_count':len(samples),'sample_errors':sample_errors,
                    'peak_device_memory_mib':max((row['memory_used_mib'] for row in samples),default=None),
                    'peak_device_utilization_percent':max((row['utilization_pct'] for row in samples),default=None),
                    'scope':'Device-wide samples, including other applications; not isolated model allocation.'}
            except Exception as error:
                remember('gpu_summary',error,finalization=True)
        report['finalization_failures'] = failures
        report['finalization_status'] = 'failed' if failures else 'completed'
        report['report_stage'] = 'final-attempt'
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        try:
            write_report(destination,report)
        except Exception as error:
            if isinstance(pending_error,asyncio.CancelledError):
                raise pending_error from error
            if pending_error is not None and pending_error is not error:
                raise error from pending_error
            raise
    if pending_error is not None:
        raise pending_error
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vllm-executable", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except (KeyboardInterrupt,asyncio.CancelledError):
        parser.exit(130, 'Serving run cancelled; inspect any retained report and its revision/time.\n')
    except Exception as error:
        parser.exit(2, f'Serving run blocked or failed ({type(error).__name__}); inspect preflight and any retained report.\n')
    return int(not result["source_unchanged"])


if __name__ == "__main__":
    raise SystemExit(main())
