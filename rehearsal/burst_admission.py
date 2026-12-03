"""Verify overload handling and stream-slot recovery over real loopback HTTP."""

import argparse
import asyncio
import json
import os
import secrets
import socket
import tempfile
from collections import Counter
from contextlib import AsyncExitStack, aclosing, asynccontextmanager
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx

from platform_local.recovery import status_code
from platform_local.vllm_backend import event_data
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.loopback import git_revision, start_server
from rehearsal.protocol_fixture import HOLD_PROMPT


BURST_SIZE = 24
CAPACITY = 2
CHAT = "/v1/chat/completions"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def payload(prompt, *, stream=False):
    return {"model": "local-test", "messages": [{"role": "user", "content": prompt}], "stream": stream}


@asynccontextmanager
async def hold_stream(client):
    async with client.stream("POST", CHAT, json=payload(HOLD_PROMPT, stream=True)) as response:
        require(response.status_code == 200, "Held stream was not admitted.")
        async with aclosing(event_data(response)) as events:
            first = json.loads(await anext(events))
            require(first["type"] == "delta" and first["delta"] == "begin:original", "Fixture did not hold the stream.")
            yield events


async def metrics(client):
    response = await client.get("/metrics")
    response.raise_for_status()
    return response.json()


async def await_slots(client, active):
    async with asyncio.timeout(3):
        while (snapshot := await metrics(client))["active"] != active:
            await asyncio.sleep(0.025)
    return snapshot


async def reject(client, prompt):
    started = perf_counter()
    response = await client.post(CHAT, json=payload(prompt))
    elapsed_ms = (perf_counter() - started) * 1000
    require(response.status_code == 429, "Saturated gateway did not respond with HTTP 429.")
    error = response.json()["error"]
    request_id = response.headers["X-Request-ID"]
    require(
        response.headers.get("Retry-After") == "1" and error == {"category": "capacity_exceeded", "request_id": request_id},
        "Overload response did not preserve the retry or request-ID contract.",
    )
    return request_id, elapsed_ms


async def exact_answer(client, case):
    response = await client.post(CHAT, json=payload(case["prompt"]))
    require(response.status_code == 200 and response.json()["result"] == case["expected"],
            f"Fixture answer failed for {case['id']}.")


async def exercise(client, marker, cases):
    async with hold_stream(client) as survivor:
        async with hold_stream(client):
            saturated = await metrics(client)
            require(saturated["active"] == CAPACITY, "Both streams must hold admission slots.")
            rejected = await asyncio.gather(*(reject(client, cases[0]["prompt"]) for _ in range(BURST_SIZE)))
            ids, elapsed = zip(*rejected)
            require(len(set(ids)) == BURST_SIZE, "Burst response request IDs were not unique.")
            require((await metrics(client))["active"] == CAPACITY, "A stream ended during the burst.")

        after_disconnect = await await_slots(client, 1)
        require(after_disconnect["outcomes"].get("cancelled") == 1, "Disconnect did not cancel exactly one stream.")
        await exact_answer(client, cases[0])
        while_held = await metrics(client)
        require(while_held["active"] == 1, "The remaining stream lost its slot during recovery.")

        marker.touch()
        tail = [json.loads(event) async for event in survivor]
        require([item["type"] for item in tail] == ["delta", "completed"]
                and tail[0]["delta"] == "end:original", "The remaining stream did not complete cleanly.")

    after_drain = await await_slots(client, 0)
    by_language = Counter()
    for case in cases:
        await exact_answer(client, case)
        by_language[case["language"]] += 1
    final = await metrics(client)
    require(final == {"active": 0, "outcomes": {
        "capacity_exceeded": BURST_SIZE, "cancelled": 1, "completed": len(cases) + 2,
    }}, "Gateway counters did not reconcile with the caller trace.")

    return {
        "max_concurrent": CAPACITY,
        "held_streams": saturated["active"],
        "burst": {
            "attempted": BURST_SIZE, "http_429": len(ids), "retry_after_seconds": 1,
            "unique_request_ids": len(set(ids)), "median_response_ms": round(median(elapsed), 3),
            "max_response_ms": round(max(elapsed), 3),
        },
        "active_after_disconnect": after_disconnect["active"],
        "exact_answer_while_survivor_held": True,
        "surviving_stream_completed": True,
        "active_after_drain": after_drain["active"],
        "post_burst_exact_by_language": dict(by_language),
        "final_gateway_metrics": final,
    }


async def rehearse(revision, revision_source):
    dataset_path = DATASETS["bilingual-holdout-v1"]
    dataset, digest, cases = load_dataset(dataset_path)
    token = secrets.token_urlsafe(24)
    async with AsyncExitStack() as stack:
        directory = stack.enter_context(tempfile.TemporaryDirectory(prefix="inference-admission-"))
        marker = Path(directory) / "resume"
        upstream, address = await start_server(
            stack, "rehearsal.protocol_fixture:app", socket.create_server(("127.0.0.1", 0)),
            environment={
                **os.environ, "FIXTURE_DATASET": str(dataset_path), "FIXTURE_FAULT": "",
                "FIXTURE_HOLD_ORIGIN": "original", "FIXTURE_HOLD_MARKER": str(marker),
            },
        )
        gateway, address = await start_server(
            stack, "platform_local.vllm_backend:create_vllm_app", socket.create_server(("127.0.0.1", 0)),
            factory=True,
            environment={
                **os.environ, "VLLM_ORIGIN": f"http://127.0.0.1:{address[1]}", "VLLM_MODEL": "fixture",
                "VLLM_UPSTREAM_TOKEN": "", "LOCAL_GATEWAY_TOKEN": token,
                "GATEWAY_MAX_CONCURRENT": str(CAPACITY), "GATEWAY_TIMEOUT_SECONDS": "20",
            },
        )
        client = await stack.enter_async_context(httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{address[1]}", headers={"Authorization": f"Bearer {token}"},
            timeout=5, trust_env=False,
        ))
        async with asyncio.timeout(10):
            while await status_code(client, "/readyz") != 200:
                require(upstream.returncode is None and gateway.returncode is None, "Serving process exited at startup.")
                await asyncio.sleep(0.05)
        async with asyncio.timeout(14):
            result = await exercise(client, marker, cases)
    return {
        "schema_version": 1, "environment": "loopback-protocol-fixture-no-gpu",
        "git_revision": revision, "revision_source": revision_source, "dataset": dataset,
        "dataset_sha256": digest, **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", help="Declare a Git revision when running outside a checkout.")
    args = parser.parse_args()
    try:
        revision, source = (args.revision, "operator-declared") if args.revision else git_revision()
        report = asyncio.run(rehearse(revision, source))
    except (OSError, RuntimeError, TimeoutError, ValueError, httpx.HTTPError) as error:
        parser.exit(1, f"Admission rehearsal failed: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
