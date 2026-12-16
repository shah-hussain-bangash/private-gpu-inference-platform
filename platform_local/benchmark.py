"""Measure synthetic requests through the gateway over its streaming API."""

import argparse
import asyncio
import json
import math
import os
from collections import Counter
from time import perf_counter

import httpx

from platform_local.vllm_backend import event_data, validated_origin
from rehearsal.evidence_json import strict_loads


FIXTURES = (
    ("en", "Return exactly the word approved with no punctuation.", "approved"),
    ("ar", "أجب بكلمة موافق فقط دون علامات ترقيم.", "موافق"),
)


async def sample(client, fixture, *, observe_output=None, observe_event=None, observe_response=None,
                 observe_failure=None, request_headers=None, request_trace=None, max_tokens=16, model="local-test"):
    language, prompt, expected = fixture
    started = perf_counter()
    first = None
    text = []
    standard_finished = False
    payload = {
        "model": model, "stream": True, "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    options = {}
    if request_headers is not None:
        options['headers'] = request_headers
    if request_trace is not None:
        options['extensions'] = {'trace': request_trace}
    try:
        async with client.stream("POST", "/v1/chat/completions", json=payload, **options) as response:
            if observe_response is not None:
                observe_response(response.status_code, response.headers)
            if not response.is_success:
                return language, f"http_{response.status_code}", None, None, False
            async for data in event_data(response):
                if data == "[DONE]":
                    if not standard_finished:
                        return language, "incomplete_stream", None, None, False
                    event = {"type": "completed"}
                else:
                    event = strict_loads(data)
                    if not isinstance(event, dict):
                        raise ValueError("Expected an event object.")
                    if "error" in event:
                        event = {"type": "backend_failure"}
                    elif event.get("object") == "chat.completion.chunk":
                        choices = event.get("choices")
                        if not isinstance(choices, list) or len(choices) > 1:
                            raise ValueError("Expected at most one completion choice.")
                        if not choices:
                            continue
                        choice = choices[0]
                        if (not isinstance(choice, dict) or type(choice.get("index")) is not int
                                or choice["index"] != 0 or not isinstance(choice.get("delta"), dict)):
                            raise ValueError("Invalid completion choice.")
                        delta = choice["delta"].get("content")
                        if delta is not None:
                            if not isinstance(delta, str):
                                raise ValueError("Expected text content.")
                            delta.encode("utf-8")
                        if choice.get("finish_reason") in {"stop", "length"}:
                            standard_finished = True
                        if not delta:
                            continue
                        event = {"type": "delta", "delta": delta}
                kind = event["type"]
                if kind == "delta":
                    delta = event["delta"]
                    if not isinstance(delta, str):
                        raise ValueError("Expected text content.")
                    delta.encode("utf-8")
                    if not delta:
                        continue
                    if first is None:
                        first = perf_counter() - started
                        if observe_event is not None:
                            observe_event("first_delta")
                    text.append(delta)
                elif kind == "completed":
                    if first is None:
                        return language, "empty_output", None, None, False
                    output = "".join(text).strip()
                    if observe_output is not None:
                        observe_output(output)
                    return (
                        language, "completed", first, perf_counter() - started,
                        output == expected,
                    )
                else:
                    terminal = kind if kind in {"generation_timeout", "backend_failure"} else "unexpected_event"
                    return language, terminal, None, None, False
    except httpx.TimeoutException as error:
        if observe_failure is not None:
            observe_failure(type(error).__name__)
        return language, "client_timeout", None, None, False
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as error:
        if observe_failure is not None:
            observe_failure(type(error).__name__)
        if observe_event is not None and isinstance(error, httpx.NetworkError):
            observe_event("network_error")
        return language, "transport_or_protocol_error", None, None, False
    return language, "incomplete_stream", None, None, False


def p95_ms(values):
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[math.ceil(0.95 * len(ordered)) - 1] * 1000, 3)


async def run(client, requests: int, concurrency: int, warmup: int, *, run_label: str) -> dict:
    if not 1 <= concurrency <= requests <= 1_000 or not 0 <= warmup <= 100:
        raise ValueError("Require 1 <= concurrency <= requests <= 1000 and 0 <= warmup <= 100.")
    warmup_outcomes = Counter()
    for index in range(warmup):
        _, status, *_ = await sample(client, FIXTURES[index % len(FIXTURES)])
        warmup_outcomes[status] += 1

    indices = iter(range(requests))

    async def worker():
        return [await sample(client, FIXTURES[index % len(FIXTURES)]) for index in indices]

    started = perf_counter()
    batches = await asyncio.gather(*(worker() for _ in range(concurrency)))
    elapsed = perf_counter() - started
    results = [result for batch in batches for result in batch]
    completed = [result for result in results if result[1] == "completed"]
    exact_match = {
        language: {
            "attempted": sum(item[0] == language for item in results),
            "matched": sum(item[0] == language and item[4] for item in results),
        }
        for language, *_ in FIXTURES
    }
    return {
        "schema_version": 1,
        "run_label": run_label,
        "workload": "synthetic-bilingual-exact-response-v1",
        "requests": requests,
        "concurrency": concurrency,
        "warmup_outcomes": dict(warmup_outcomes),
        "elapsed_seconds": round(elapsed, 4),
        "outcomes": dict(Counter(result[1] for result in results)),
        "successful_requests_per_second": round(len(completed) / elapsed, 3),
        "p95_time_to_first_delta_ms": p95_ms([result[2] for result in completed]),
        "p95_completion_ms": p95_ms([result[3] for result in completed]),
        "exact_match": exact_match,
    }


async def async_main(args):
    origin = validated_origin(args.origin)
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN to the gateway application token.")
    async with httpx.AsyncClient(
        base_url=origin, headers={"Authorization": f"Bearer {token}"},
        timeout=30, trust_env=False, follow_redirects=False,
    ) as client:
        return await run(client, args.requests, args.concurrency, args.warmup, run_label=args.label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--label", required=True)
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--warmup", type=int, default=2)
    args = parser.parse_args()
    try:
        result = asyncio.run(async_main(args))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result["outcomes"].get("completed", 0) != result["requests"])


if __name__ == "__main__":
    raise SystemExit(main())
