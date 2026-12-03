"""Export paginated release audit events for ingestion into an append-only audit store."""

import argparse
import asyncio
import json
import os

import httpx

from platform_local.vllm_backend import validated_origin


async def export_events(client, after, pages):
    captured = []
    for _ in range(pages):
        response = await client.get("/internal/releases/history", params={"after": after, "limit": 200})
        events = response.raise_for_status().json()["events"]
        generations = [item["generation"] for item in events]
        if generations != list(range(after + 1, after + 1 + len(events))):
            raise ValueError("The audit response contains a generation gap.")
        captured.extend(events)
        if events:
            after = generations[-1]
        if len(events) < 200:
            break
    return {"cursor": after, "events": captured}


async def run(args):
    origin = validated_origin(args.origin)
    token = os.environ["LOCAL_RELEASE_TOKEN"]
    if not origin.startswith("https://") or not token:
        raise ValueError("Use approved HTTPS and an authorized release audit credential.")
    async with httpx.AsyncClient(base_url=origin, timeout=15, trust_env=False, follow_redirects=False,
                                 headers={"Authorization": "Bearer " + token}) as client:
        return await export_events(client, args.after, args.pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--after", type=int, default=0)
    parser.add_argument("--pages", type=int, default=10)
    args = parser.parse_args()
    if not 0 <= args.after < 2**63 or not 1 <= args.pages <= 50:
        parser.error("Supply a valid cursor and between 1 and 50 pages.")
    try:
        result = asyncio.run(run(args))
    except (KeyError, ValueError, httpx.HTTPError) as error:
        parser.exit(2, f"Audit export could not complete ({type(error).__name__}).\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
