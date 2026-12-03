"""Publish staging reports from an approved collector or pipeline."""

import argparse
import json
import os
from pathlib import Path

import httpx

from platform_local.staging_reports import REPORT_TYPES, ReportIntake
from platform_local.vllm_backend import validated_origin


def publish_reports(origin, revision, deployment, kind, reports):
    origin = validated_origin(origin)
    token = os.environ["LOCAL_RELEASE_TOKEN"]
    if not origin.startswith("https://") or not token:
        raise ValueError("Use the approved HTTPS gateway with a release-operator credential.")
    with httpx.Client(base_url=origin, headers={"Authorization": "Bearer " + token},
                      timeout=20, trust_env=False, follow_redirects=False) as client:
        endpoint = "/internal/operations/production-review"
        current = client.get(endpoint).raise_for_status().json()
        if revision != current["deployed_git_revision"]:
            raise ValueError("The requested Git revision is different from the deployed gateway.")
        latest = current["latest"]
        intake = ReportIntake(git_revision=revision, deployment=deployment,
                              kind=kind, base_review=latest["id"] if latest else None, reports=reports)
        body = intake.model_dump_json().encode()
        if len(body) > 524_288:
            raise ValueError("Staging report payload exceeds 512 KiB.")
        response = client.post(endpoint + "/intake", content=body, headers={"Content-Type": "application/json"})
        return response.raise_for_status().json()["id"]


def publish(args):
    reports = []
    for path in args.reports:
        with path.open("rb") as source:
            reports.append(json.loads(source.read(524_289)))
    if args.metadata:
        with args.metadata.open("rb") as source:
            additions = json.loads(source.read(524_289))
        if not isinstance(additions, dict) or additions.keys() & reports[0].keys():
            raise ValueError("Metadata may only provide additional fields on the first report.")
        reports[0].update(additions)
    return publish_reports(args.origin, args.revision, args.deployment, args.kind, reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--deployment", required=True)
    parser.add_argument("--kind", choices=[item[0] for item in REPORT_TYPES], required=True)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        print(publish(args))
    except (OSError, KeyError, ValueError, TypeError, httpx.HTTPError) as error:
        parser.exit(2, f"Evidence publishing did not complete ({type(error).__name__}). Verify the source reports and current review.\n")


if __name__ == "__main__":
    main()
