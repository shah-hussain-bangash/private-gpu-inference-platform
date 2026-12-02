"""Score the frozen bilingual synthetic corpus against a rehearsal gateway."""

import argparse
import asyncio
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import httpx

from platform_local.benchmark import sample
from platform_local.vllm_backend import validated_origin


DATASET = Path(__file__).resolve().parents[1] / "evaluation" / "bilingual-v1.json"
LANGUAGES = {"ar", "en"}
CATEGORIES = {"extraction", "citation", "abstention"}


def load_dataset(path=DATASET):
    payload = path.read_bytes()
    document = json.loads(payload)
    cases = document["cases"]
    ids = set()
    pairs = defaultdict(dict)
    coverage = set()
    for case in cases:
        case_id, language, category = case["id"], case["language"], case["category"]
        if (
            case_id in ids or language not in LANGUAGES or category not in CATEGORIES
            or not case_id.endswith("-" + language)
            or not case["prompt"].strip() or not case["expected"].strip()
        ):
            raise ValueError("Invalid, duplicate or incomplete evaluation case.")
        ids.add(case_id)
        pairs[case_id.rsplit("-", 1)[0]][language] = (category, case["expected"])
        coverage.add((language, category))
    if (
        coverage != {(language, category) for language in LANGUAGES for category in CATEGORIES}
        or any(set(pair) != LANGUAGES or pair["en"] != pair["ar"] for pair in pairs.values())
    ):
        raise ValueError("Require matching English and Arabic pairs across the three evaluation categories.")
    return document["dataset"], hashlib.sha256(payload).hexdigest(), cases


def parse_threshold(value):
    if value is None:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("Exact-match threshold must be a decimal from 0 to 1.") from error
    if not number.is_finite() or not 0 <= number <= 1:
        raise ValueError("Exact-match threshold must be a decimal from 0 to 1.")
    return number


async def evaluate(client, *, label, revision, environment, threshold=None, capture_id=None):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Provide a full lowercase Git SHA.")
    if capture_id is not None and not re.fullmatch(r"[0-9a-f]{32}", capture_id):
        raise ValueError("Provide the session report's 32-character capture ID.")
    dataset, digest, cases = load_dataset()
    results = []
    groups = defaultdict(Counter)
    for case in cases:
        language, outcome, _, _, matched = await sample(
            client, (case["language"], case["prompt"], case["expected"]),
        )
        for key in ((language,), (language, case["category"])):
            groups[key].update({
                "attempted": 1, "completed": int(outcome == "completed"),
                "matched": int(outcome == "completed" and matched),
            })
        results.append({
            "id": case["id"], "language": language, "category": case["category"],
            "outcome": outcome, "exact_match": outcome == "completed" and matched,
        })
    by_language = {language: dict(groups[(language,)]) for language in sorted(LANGUAGES)}
    by_category = {
        category: {language: dict(groups[(language, category)]) for language in sorted(LANGUAGES)}
        for category in sorted(CATEGORIES)
    }
    if any(row["attempted"] != row["completed"] for row in by_language.values()):
        status = "incomplete_serving"
    elif threshold is None:
        status = "measured_only"
    elif all(row["matched"] >= threshold * row["attempted"] for row in by_language.values()):
        status = "threshold_met"
    else:
        status = "threshold_missed"
    return {
        "schema_version": 1, "label": label, "git_revision": revision,
        "declared_environment": environment, "dataset": dataset, "dataset_sha256": digest,
        "declared_capture_id": capture_id,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "min_exact_match_each_language": str(threshold) if threshold is not None else None,
        "status": status, "by_language": by_language, "by_category": by_category, "cases": results,
    }


async def run_cli(args):
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN for the approved rehearsal gateway.")
    async with httpx.AsyncClient(
        base_url=validated_origin(args.origin), headers={"Authorization": f"Bearer {token}"},
        timeout=30, trust_env=False, follow_redirects=False,
    ) as client:
        return await evaluate(
            client, label=args.label, revision=args.revision, environment=args.environment,
            threshold=parse_threshold(args.min_exact_match), capture_id=args.capture_id,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--label", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--environment", required=True, choices=("protocol-fixture", "cpu-model", "operator-approved-endpoint"))
    parser.add_argument("--min-exact-match")
    parser.add_argument("--capture-id")
    try:
        report = asyncio.run(run_cli(parser.parse_args()))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Evaluation error: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(report["status"] in {"incomplete_serving", "threshold_missed"})


if __name__ == "__main__":
    raise SystemExit(main())
