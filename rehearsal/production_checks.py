"""Produce staging evidence for application integration, controlled failover and measured workload cost."""

import argparse
import asyncio
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from time import monotonic

import httpx

from platform_local.vllm_backend import validated_origin


def cost_report(source, budget):
    billing = json.loads(source)
    currency = billing["currency"]
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha() or currency != currency.upper():
        raise ValueError("Supply a three-letter currency code.")
    start = datetime.fromisoformat(billing["window_start"])
    end = datetime.fromisoformat(billing["window_end"])
    if start.utcoffset() is None or end.utcoffset() is None or start >= end:
        raise ValueError("Supply a positive billing window with timezone-aware timestamps.")
    workloads = []
    for row in billing["workloads"]:
        charge = Decimal(str(row["actual_charge"]))
        success = row["successful_requests"]
        if not charge.is_finite() or charge < 0 or type(success) is not int or success < 0:
            raise ValueError("Charges and request counts must be nonnegative and finite.")
        workloads.append({"name": row["name"], "charge": str(charge), "successful_requests": success,
                          "per_1000_successes": str(charge * 1000 / success) if success else None})
    if not workloads or len({row["name"] for row in workloads}) != len(workloads):
        raise ValueError("Supply billing evidence for distinct workloads.")
    if not budget.is_finite() or budget < 0:
        raise ValueError("The approved window budget must be finite and nonnegative.")
    total = sum(Decimal(row["charge"]) for row in workloads)
    return {"currency": currency, "window_start": start.isoformat(), "window_end": end.isoformat(),
            "input_sha256": sha256(source).hexdigest(), "total_charge": str(total),
            "budget": str(budget), "budget_exceeded": total > budget, "workloads": workloads}


async def check_nawa(client, path, cases, gateway=None):
    results = []
    for case in cases:
        response = await client.post(path, json={"language": case["language"], "document": case["document"]})
        data = response.json() if response.is_success else {}
        request_id = data.get("inference_request_id")
        revision = data.get("model_revision")
        matched = bool(request_id) and bool(revision) and data.get("result") == case["expected"]
        correlated = None if gateway is None else matched and await correlate_request(gateway, request_id, revision)
        results.append({"case": case["id"], "language": case["language"], "status": response.status_code,
                        "inference_request_id": request_id, "model_revision": revision,
                        "gateway_correlated": correlated, "passed": matched and correlated is not False})
    return {"passed": bool(results) and {row["language"] for row in results} == {"en", "ar"}
            and all(row["passed"] for row in results), "gateway_correlation_required": gateway is not None,
            "cases": results}


async def correlate_request(gateway, request_id, revision):
    if not isinstance(request_id, str) or not re.fullmatch(r"[0-9a-f]{32}", request_id):
        return False
    response = await gateway.get("/internal/operations/requests", params={
        "request_id": request_id, "minutes": 5, "limit": 1,
    })
    response.raise_for_status()
    records = response.json()["requests"]
    return any(record["request_id"] == request_id and record["revision"] == revision
               and record["outcome"] == "completed" for record in records)


async def observe_recovery(client, expected, limit, consecutive=3):
    start = monotonic()
    attempts = 0
    good = 0
    saw_failure = False
    while monotonic() - start < limit:
        attempts += 1
        try:
            response = await client.post("/v1/chat/completions", json={
                "model": "local-test", "messages": [{"role": "user", "content": "What is 2 + 2? Reply with 4 only."}],
                "max_tokens": 8,
            })
            ready = response.is_success and response.headers.get("X-Model-Revision") == expected
        except httpx.HTTPError:
            ready = False
        if not ready:
            good = 0
            saw_failure = True
        elif saw_failure:
            good += 1
            if good == consecutive:
                break
        await asyncio.sleep(1)
    return {"saw_interruption": saw_failure, "consecutive_successes": good, "attempts": attempts,
            "seconds_from_start": round(monotonic() - start, 2), "passed": saw_failure and good == consecutive}


async def remote(args):
    origin = validated_origin(args.origin)
    if not origin.startswith("https://"):
        raise ValueError("Use an approved HTTPS staging origin.")
    token = os.environ["NAWA_CHECK_TOKEN" if args.command == "nawa" else "LOCAL_GATEWAY_TOKEN"]
    if not token:
        raise ValueError("A workload bearer token is required.")
    async with httpx.AsyncClient(base_url=origin, timeout=5, trust_env=False, follow_redirects=False,
                                 headers={"Authorization": "Bearer " + token}) as client:
        if args.command == "nawa":
            if not args.path.startswith("/") or args.path.startswith("//") or "?" in args.path or "#" in args.path:
                raise ValueError("Use an absolute path on the supplied application origin.")
            cases = json.loads(args.cases.read_text())
            if not args.gateway_origin:
                return await check_nawa(client, args.path, cases)
            gateway_origin = validated_origin(args.gateway_origin)
            operator_token = os.environ["LOCAL_RELEASE_TOKEN"]
            if not gateway_origin.startswith("https://") or not operator_token or operator_token == token:
                raise ValueError("Use a private HTTPS gateway and a distinct operator credential.")
            async with httpx.AsyncClient(
                base_url=gateway_origin, timeout=5, trust_env=False, follow_redirects=False,
                headers={"Authorization": "Bearer " + operator_token},
            ) as gateway:
                return await check_nawa(client, args.path, cases, gateway)
        if not 5 <= args.limit <= 900:
            raise ValueError("Set a recovery observation limit between 5 and 900 seconds.")
        return await observe_recovery(client, args.expected_revision, args.limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    cost = commands.add_parser("cost")
    cost.add_argument("--billing", type=Path, required=True)
    cost.add_argument("--budget", type=Decimal, required=True)
    nawa = commands.add_parser("nawa")
    nawa.add_argument("--origin", required=True)
    nawa.add_argument("--path", required=True)
    nawa.add_argument("--gateway-origin", help="Correlate the returned request IDs with protected gateway telemetry.")
    nawa.add_argument("--cases", required=True, type=Path)
    recovery = commands.add_parser("recovery")
    recovery.add_argument("--origin", required=True)
    recovery.add_argument("--expected-revision", required=True)
    recovery.add_argument("--limit", type=int, default=120)
    args = parser.parse_args()
    try:
        result = (cost_report(args.billing.read_bytes(), args.budget) if args.command == "cost"
                  else asyncio.run(remote(args)))
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, httpx.HTTPError) as error:
        parser.exit(2, f"Evidence collection could not complete ({type(error).__name__}).\n")
    print(json.dumps({"recorded_at": datetime.now(timezone.utc).isoformat(), **result}, indent=2))
    return int(result.get("budget_exceeded", False) or not result.get("passed", True))


if __name__ == "__main__":
    raise SystemExit(main())
