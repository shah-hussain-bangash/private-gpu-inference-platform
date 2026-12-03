"""Publish matched billing evidence and signal a budget breach to the scheduler."""

import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

import httpx

from rehearsal.production_checks import cost_report
from rehearsal.publish_evidence import publish_reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--deployment", required=True)
    parser.add_argument("--billing", required=True, type=Path)
    parser.add_argument("--budget", required=True, type=Decimal)
    args = parser.parse_args()
    try:
        with args.billing.open("rb") as source:
            raw = source.read(524_289)
        if len(raw) > 524_288:
            raise ValueError("Billing export exceeds 512 KiB.")
        report = cost_report(raw, args.budget)
        receipt = publish_reports(args.origin, args.revision, args.deployment, "cost", [report])
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation, httpx.HTTPError) as error:
        parser.exit(2, f"Cost evidence was not published ({type(error).__name__}).\n")
    print(json.dumps({"review_id": receipt, "budget_exceeded": report["budget_exceeded"]}))
    return int(report["budget_exceeded"])


if __name__ == "__main__":
    raise SystemExit(main())
