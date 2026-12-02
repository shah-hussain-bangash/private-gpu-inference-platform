"""Decide whether bilingual quality evidence meets an operator's release thresholds."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from rehearsal.evaluate import DATASETS, load_dataset, parse_threshold


def assess(report, *, dataset_path, revision, environment, max_output_tokens, minima):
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
    for row in observed_cases:
        case = expected_cases.pop(row["id"], None)
        if case != (row["language"], row["category"]):
            raise ValueError("The report contains an unknown, duplicate, or mislabeled case.")
        completed = row["outcome"] == "completed"
        matched = row["exact_match"]
        if not isinstance(row["outcome"], str) or type(matched) is not bool or (matched and not completed):
            raise ValueError("Invalid case outcome or exact-match result.")
        tally = tallies[row["language"]]
        tally["attempted"] += 1
        tally["completed"] += int(completed)
        tally["matched"] += int(matched)

    if report["by_language"] != tallies:
        raise ValueError("The report summary disagrees with its case outcomes.")
    languages = {}
    for language, tally in tallies.items():
        minimum = parse_threshold(str(minima[language]))
        complete = tally["attempted"] == tally["completed"]
        enough_matches = tally["matched"] >= minimum * tally["attempted"]
        languages[language] = {
            **tally,
            "minimum_exact_match": str(minimum),
            "all_requests_completed": complete,
            "accuracy_threshold_met": enough_matches,
        }
    allowed = all(row["all_requests_completed"] and row["accuracy_threshold_met"] for row in languages.values())
    return {**claims, "decision": "allow" if allowed else "block", "by_language": languages}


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
    args = parser.parse_args()
    try:
        raw = args.report.read_bytes()
        decision = assess(
            json.loads(raw), dataset_path=DATASETS[args.dataset], revision=args.revision,
            environment=args.environment, max_output_tokens=args.max_output_tokens,
            minima={"en": args.minimum_english, "ar": args.minimum_arabic},
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        parser.exit(2, f"Invalid release evidence: {error}\n")
    decision["input_report_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(decision, indent=2))
    return int(decision["decision"] == "block")


if __name__ == "__main__":
    raise SystemExit(main())
