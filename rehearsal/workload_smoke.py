"""Send a synthetic procurement workload through the authenticated inference gateway."""

import argparse
import asyncio
import json
import os

import httpx

from platform_local.vllm_backend import validated_origin
from rehearsal.evaluate import DATASETS, load_dataset


async def run_workload(client: httpx.AsyncClient) -> dict:
    dataset, digest, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
    results = []
    for case in cases:
        response = await client.post("/v1/chat/completions", json={
            "model": "local-test",
            "messages": [{"role": "user", "content": case["prompt"]}],
            "max_tokens": 16,
        })
        results.append({
            "case": case["id"], "language": case["language"], "category": case["category"],
            "http_status": response.status_code, "request_id": response.headers.get("X-Request-ID"),
            "serving_revision": response.headers.get("X-Model-Revision"),
            "exact_match": response.status_code == 200 and response.json().get("result", "").strip() == case["expected"],
        })
    return {"dataset": dataset, "dataset_sha256": digest, "synthetic": True,
            "exact_matches": sum(row["exact_match"] for row in results), "requests": results}


async def run(args):
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN to the enrolled workload bearer token.")
    async with httpx.AsyncClient(
        base_url=validated_origin(args.origin), timeout=15, trust_env=False, follow_redirects=False,
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        return await run_workload(client)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    args = parser.parse_args()
    try:
        report = asyncio.run(run(args))
    except (OSError, ValueError, httpx.HTTPError) as error:
        parser.exit(2, f"Workload verification could not complete ({type(error).__name__}).\n")
    print(json.dumps(report, indent=2))
    return int(report["exact_matches"] != len(report["requests"]))


if __name__ == "__main__":
    raise SystemExit(main())
