"""Measure the caller's experience during the disposable Kubernetes release drill."""

import argparse
import asyncio
import json
import os
import time
from collections import Counter
from ipaddress import IPv4Address
from pathlib import Path
from uuid import uuid4

import httpx

from platform_local.benchmark import sample
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.trace_gateway import HEADER, Trace, safe_fields


PHASES = {
    "replacement": ("stable", "candidate_requested", "rollback_requested", "finished"),
    "isolated": ("stable", "candidate_requested", "candidate_rejected", "finished"),
    "live_loss": ("stable", "loss_requested", "recovery_verified", "finished"),
    "worker_loss": ("stable", "loss_requested", "node_unready", "survivor_only",
                    "restart_requested", "replicas_restored", "quality_verified", "finished"),
    "replicated_loss": ("stable", "loss_requested", "survivor_only", "replicas_restored",
                        "recovery_verified", "finished"),
    "promotion": ("stable", "promotion_requested", "promotion_converged",
                  "switchback_requested", "switchback_converged", "finished"),
}
POLL_INTERVAL = 0.25
REQUEST_TIMEOUT = 1.0
OBSERVATION_TIMEOUT = 210

RETRY_DELAY_SECONDS = 0.10
RETRYABLE_OUTCOMES = {"client_timeout", "http_502", "http_503", "http_504"}


async def sample_correlated_probe(client, fixture):
    records = []
    trace = Trace(uuid4().hex, 'caller', sink=records.append)
    response = {}
    def observed_response(status, headers):
        response.update(safe_fields({'status':status, 'request_id':headers.get('x-request-id'),
                                     'model_revision':headers.get('x-model-revision')}))
        trace.emit('response.headers', **response)
    def observed_event(event):
        if event in ('first_delta','network_error'):
            trace.emit('caller.'+event)
    result = await sample(client, fixture, observe_response=observed_response, observe_event=observed_event,
        observe_failure=lambda kind: trace.emit('caller.failure', exception_type=kind),
        request_headers={HEADER:trace.probe_id}, request_trace=trace.http_event)
    # Transport generator finalisation may run later. Keep checkpoint and final
    # caller evidence at the same observation boundary instead of sharing a list.
    return result, {'probe_id':trace.probe_id, **response, 'events':list(records), 'events_dropped':trace.dropped}


async def sample_worker_probe(client, fixture):
    """Retry one synthetic probe only when its first attempt failed before any output."""
    async def attempt():
        events = set()
        started = time.monotonic()
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                _, outcome, _, _, exact = await sample(client, fixture, observe_event=events.add)
        except TimeoutError:
            outcome, exact = "client_timeout", False
        return {
            "outcome": outcome, "exact_match": exact, "delta_seen": "first_delta" in events,
            "elapsed_seconds": round(time.monotonic() - started, 4),
        }, "network_error" in events

    first, network_error = await attempt()
    attempts = [first]
    if not first["delta_seen"] and (network_error or first["outcome"] in RETRYABLE_OUTCOMES):
        await asyncio.sleep(RETRY_DELAY_SECONDS)
        second, _ = await attempt()
        attempts.append(second)
    return attempts


def summarize(phases, samples):
    outcomes = Counter()
    counts = Counter()
    for row in samples:
        requests = row["requests"]
        outcomes.update(request["outcome"] for request in requests)
        if any(request["outcome"] != "completed" for request in requests):
            counts["incomplete_pairs"] += 1
        elif not all(request["exact_match"] for request in requests):
            counts["incorrect_pairs"] += 1
        else:
            counts["correct_pairs"] += 1

    rollback = phases.get("rollback_requested")
    correct_after_rollback = next((
        row for row in samples
        if rollback is not None and row["started"] >= rollback and all(
            request["outcome"] == "completed" and request["exact_match"] for request in row["requests"]
        )
    ), None)
    return {
        "sample_pairs": len(samples),
        "incomplete_pairs": counts["incomplete_pairs"],
        "incorrect_pairs": counts["incorrect_pairs"],
        "correct_pairs": counts["correct_pairs"],
        "request_outcomes": dict(outcomes),
        "rollback_marker_to_correct_pair_seconds": (
            round(correct_after_rollback["completed"] - rollback, 4) if correct_after_rollback else None
        ),
    }


async def capture(client, *, phase_file, ready_file, scenario="replacement", workers=1, checkpoint_file=None):
    if workers not in (1, 2) or (workers == 2 and scenario != "promotion"):
        raise ValueError("The promotion probe supports one or two concurrent caller loops.")
    dataset, digest, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
    ids = {"holdout-source-01-en", "holdout-source-01-ar"}
    probes = [(case["language"], case["prompt"], case["expected"]) for case in cases if case["id"] in ids]
    if {probe[0] for probe in probes} != {"en", "ar"} or len(probes) != 2:
        raise ValueError("Require one English and one Arabic probe.")
    pause = 0.10 if scenario == "promotion" else POLL_INTERVAL
    samples = []
    ready_workers = set()
    origin = json.loads(phase_file.read_text())["stable"]
    checkpoint_count = 0
    checkpoint_errors = 0
    def checkpoint(row):
        nonlocal checkpoint_count, checkpoint_errors
        if checkpoint_file is None or checkpoint_errors or checkpoint_count >= 2002:
            return
        if checkpoint_count == 2001:
            row = {'type':'limit_reached','record_limit':2001}
        try:
            with checkpoint_file.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(row, separators=(',',':'))+'\n')
            checkpoint_count += 1
        except OSError:
            checkpoint_errors += 1
    if checkpoint_file is not None:
        try:
            checkpoint_file.write_text('', encoding='utf-8')
        except OSError:
            checkpoint_errors += 1
        checkpoint({'type':'start','schema_version':1,'scenario':scenario,'origin_monotonic_seconds':origin,
                    'dataset':dataset,'dataset_sha256':digest,'request_timeout_seconds':REQUEST_TIMEOUT})

    async def observe(worker):
        while True:
            phases = json.loads(phase_file.read_text())
            started = time.monotonic()
            requests = []
            for probe in probes:
                request_started = time.monotonic()
                diagnostic = None
                if scenario == "worker_loss":
                    attempts = await sample_worker_probe(client, probe)
                    language = probe[0]
                    outcome, matched = attempts[-1]["outcome"], attempts[-1]["exact_match"]
                elif scenario in {'isolated', 'promotion'}:
                    (language, outcome, _, _, matched), diagnostic = await sample_correlated_probe(client, probe)
                    attempts = None
                else:
                    language, outcome, _, _, matched = await sample(client, probe)
                    attempts = None
                requests.append({
                    "language": language, "outcome": outcome, "exact_match": matched,
                    "started_seconds": round(request_started - origin, 4),
                    "completed_seconds": round(time.monotonic() - origin, 4),
                    **({"attempts": attempts} if attempts is not None else {}),
                    **({'diagnostic': diagnostic} if diagnostic is not None else {}),
                })
                checkpoint({'type':'request','worker':worker, **requests[-1]})
            samples.append({"worker": worker, "started": started, "completed": time.monotonic(),
                            "requests": requests})
            if all(request["exact_match"] for request in requests):
                ready_workers.add(worker)
                if len(ready_workers) == workers and not ready_file.exists():
                    ready_file.touch()
            if "finished" in phases:
                return
            await asyncio.sleep(pause)

    try:
        async with asyncio.timeout(OBSERVATION_TIMEOUT):
            async with asyncio.TaskGroup() as group:
                for worker in range(1, workers + 1):
                    group.create_task(observe(worker))
    except TimeoutError as error:
        raise RuntimeError("The rehearsal did not finish before the probe deadline.") from error

    phases = json.loads(phase_file.read_text())
    samples.sort(key=lambda row: row["completed"])
    if tuple(phases) != PHASES[scenario] or list(phases.values()) != sorted(phases.values()):
        raise ValueError("The rehearsal did not record the expected phases in order.")
    summary = summarize(phases, samples)
    checkpoint({'type':'finished','summary':summary,
                'phase_elapsed_seconds':{key:round(value-origin,4) for key,value in phases.items()}})
    if scenario == "replacement" and summary["rollback_marker_to_correct_pair_seconds"] is None:
        raise ValueError("No correct bilingual sample followed the rollback marker.")
    return {
        "schema_version": 1,
        "scenario": scenario,
        "caller_loops": workers,
        "dataset": dataset,
        "dataset_sha256": digest,
        "probed_case_ids": sorted(ids),
        "pause_between_pairs_seconds": pause,
        "request_timeout_seconds": REQUEST_TIMEOUT,
        **({'checkpoint_write_errors':checkpoint_errors} if checkpoint_file is not None else {}),
        **({"retry_delay_seconds": RETRY_DELAY_SECONDS, "max_probe_attempts": 2} if scenario == "worker_loss" else {}),
        "phase_elapsed_seconds": {name: round(value - origin, 4) for name, value in phases.items()},
        "summary": summary,
        "samples": [
            {"worker": row["worker"], "started_seconds": round(row["started"] - origin, 4),
             "completed_seconds": round(row["completed"] - origin, 4), "requests": row["requests"]}
            for row in samples
        ],
    }


async def run(host, phase_file, ready_file, scenario, workers):
    token = os.environ["LOCAL_GATEWAY_TOKEN"]
    fresh_connections = scenario in {"live_loss", "replicated_loss", "worker_loss"}
    limits = httpx.Limits(max_keepalive_connections=0) if fresh_connections else httpx.Limits()
    async with httpx.AsyncClient(
        base_url=f"http://{host}:8000", headers={"Authorization": f"Bearer {token}"},
        timeout=REQUEST_TIMEOUT, trust_env=False, follow_redirects=False, limits=limits,
    ) as client:
        checkpoint = phase_file.with_suffix('.progress.jsonl') if scenario in {'isolated', 'promotion'} else None
        return await capture(client, phase_file=phase_file, ready_file=ready_file, scenario=scenario,
                             workers=workers, checkpoint_file=checkpoint)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=IPv4Address)
    parser.add_argument("phase_file", type=Path)
    parser.add_argument("ready_file", type=Path)
    parser.add_argument("--scenario", choices=PHASES, default="replacement")
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(args.host, args.phase_file, args.ready_file, args.scenario, args.workers)), indent=2))


if __name__ == "__main__":
    main()
