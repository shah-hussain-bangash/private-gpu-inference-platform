"""Send a synthetic procurement workload through the authenticated inference gateway."""

import argparse
import asyncio
from collections import Counter
import json
import os
from pathlib import Path

import httpx

from platform_local.vllm_backend import validated_origin
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.evidence_json import strict_loads
from rehearsal.workload_journal import WorkloadJournal


async def run_workload(client: httpx.AsyncClient, *, journal_path=None) -> dict:
    dataset, digest, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
    with WorkloadJournal(journal_path, dataset, digest, len(cases)) as journal:
        results = []
        for case in cases:
            journal.begin(case)
            row = {
                "case": case["id"], "language": case["language"], "category": case["category"],
                "http_status": None, "request_id": None, "serving_revision": None,
                "outcome": "transport_error", "exact_match": False,
            }
            try:
                response = await client.post("/v1/chat/completions", json={
                    "model": "local-test",
                    "messages": [{"role": "user", "content": case["prompt"]}],
                    "max_tokens": 16,
                })
            except httpx.HTTPError:
                # Retain the failed position; do not retry it or expose exception/body text.
                pass
            else:
                row.update(http_status=response.status_code, request_id=response.headers.get("X-Request-ID"),
                           serving_revision=response.headers.get("X-Model-Revision"), outcome="http_error")
                if response.status_code == 200:
                    try:
                        payload = strict_loads(response.text)
                        if not isinstance(payload, dict) or not isinstance(payload.get("result"), str):
                            raise ValueError("Invalid workload response.")
                    except ValueError:
                        row["outcome"] = "invalid_response"
                    else:
                        row.update(outcome="completed", exact_match=payload["result"].strip() == case["expected"])
            journal.finish(row)
            results.append(row)
        return {"dataset": dataset, "dataset_sha256": digest, "synthetic": True,
                "attempted": len(results), "completed": sum(row["outcome"] == "completed" for row in results),
                "outcomes": dict(Counter(row["outcome"] for row in results)),
                "exact_matches": sum(row["exact_match"] for row in results), "requests": results}

async def run(args):
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN to the enrolled workload bearer token.")
    async with httpx.AsyncClient(
        base_url=validated_origin(args.origin), timeout=15, trust_env=False, follow_redirects=False,
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        return await run_workload(client, journal_path=getattr(args, "journal", None))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--journal", type=Path, help="New local JSONL path outside the source checkout; never overwritten.")
    args = parser.parse_args()
    try:
        report = asyncio.run(run(args))
    except (OSError, ValueError, httpx.HTTPError) as error:
        parser.exit(2, f"Workload verification could not complete ({type(error).__name__}).\n")
    print(json.dumps(report, indent=2))
    return int(report["exact_matches"] != len(report["requests"]))


if __name__ == "__main__":
    raise SystemExit(main())
