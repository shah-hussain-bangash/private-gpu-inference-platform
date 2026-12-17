"""Decide whether bilingual quality evidence meets an operator's release thresholds."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from rehearsal.evaluate import CATEGORIES, DATASETS, load_dataset, meets_quality_threshold, parse_threshold
from rehearsal.evidence_json import strict_loads


def score_threshold(tally, minimum):
    return {
        **tally,
        "minimum_exact_match": str(minimum) if minimum is not None else None,
        "all_requests_completed": tally["attempted"] == tally["completed"],
        "accuracy_threshold_met": (
            meets_quality_threshold(tally["matched"], tally["attempted"], minimum) if minimum is not None else None
        ),
    }


def assess(report, *, dataset_path, revision, environment, max_output_tokens, minima,
           category_minima=None):
    dataset, digest, cases = load_dataset(dataset_path)
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Supply the full lowercase Git SHA of the tested revision.")
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 128:
        raise ValueError("Output token budget must be between 1 and 128.")
    claims = {
        "schema_version": 1,
        "git_revision": revision,
        "dataset": dataset,
        "dataset_sha256": digest,
        "declared_environment": environment,
        "max_output_tokens": max_output_tokens,
    }
    for key, expected in claims.items():
        observed = report.get(key)
        if type(observed) is not type(expected) or observed != expected:
            raise ValueError(f"Report {key} does not match the release inputs.")

    expected_cases = {case["id"]: (case["language"], case["category"]) for case in cases}
    observed_cases = report["cases"]
    if len(observed_cases) != len(expected_cases):
        raise ValueError("Require exactly one outcome for each frozen case.")
    tallies = {lang: {"attempted": 0, "completed": 0, "matched": 0} for lang in ("en", "ar")}
    category_tallies = {
        category: {lang: dict(tally) for lang, tally in tallies.items()}
        for category in sorted(CATEGORIES)
    }
    for row in observed_cases:
        case = expected_cases.pop(row["id"], None)
        if case != (row["language"], row["category"]):
            raise ValueError("The report contains an unknown, duplicate, or mislabeled case.")
        completed = row["outcome"] == "completed"
        matched = row["exact_match"]
        if not isinstance(row["outcome"], str) or type(matched) is not bool or (matched and not completed):
            raise ValueError("Invalid case outcome or exact-match result.")
        language, category = case
        for tally in (tallies[language], category_tallies[category][language]):
            tally["attempted"] += 1
            tally["completed"] += int(completed)
            tally["matched"] += int(matched)

    if report["by_language"] != tallies:
        raise ValueError("The report summary disagrees with its case outcomes.")
    if "by_category" in report and report["by_category"] != category_tallies:
        raise ValueError("The report category summary disagrees with its case outcomes.")
    category_minima = category_minima or {}
    if category_minima.keys() - CATEGORIES:
        raise ValueError("Unknown category in release thresholds.")
    thresholds = {category: parse_threshold(str(minimum)) for category, minimum in category_minima.items()}
    languages = {
        language: score_threshold(tally, parse_threshold(str(minima[language])))
        for language, tally in tallies.items()
    }
    categories = {
        category: {language: score_threshold(tally, thresholds.get(category))
                   for language, tally in grouped.items()}
        for category, grouped in category_tallies.items()
    }
    allowed = (
        all(row["all_requests_completed"] and row["accuracy_threshold_met"] for row in languages.values())
        and all(row["accuracy_threshold_met"] for category in thresholds for row in categories[category].values())
    )
    return {
        **claims, "decision": "allow" if allowed else "block",
        "by_language": languages, "by_category": categories,
    }


def add_category_threshold_options(parser):
    for category in sorted(CATEGORIES):
        parser.add_argument(f"--minimum-{category}", help=f"Minimum {category} exact match in each language (0 to 1).")


def configured_category_minima(args):
    return {
        category: minimum
        for category in sorted(CATEGORIES)
        if (minimum := getattr(args, f"minimum_{category}", None)) is not None
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--dataset", choices=tuple(DATASETS), required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--environment", required=True,
                        choices=("protocol-fixture", "cpu-model", "operator-approved-endpoint"))
    parser.add_argument("--max-output-tokens", type=int, required=True)
    parser.add_argument("--minimum-english", required=True)
    parser.add_argument("--minimum-arabic", required=True)
    add_category_threshold_options(parser)
    args = parser.parse_args()
    try:
        raw = args.report.read_bytes()
        decision = assess(
            strict_loads(raw), dataset_path=DATASETS[args.dataset], revision=args.revision,
            environment=args.environment, max_output_tokens=args.max_output_tokens,
            minima={"en": args.minimum_english, "ar": args.minimum_arabic},
            category_minima=configured_category_minima(args),
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        parser.exit(2, "Invalid release evidence: input could not be verified.\n")
    decision["input_report_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(decision, indent=2))
    return int(decision["decision"] == "block")


if __name__ == "__main__":
    raise SystemExit(main())
