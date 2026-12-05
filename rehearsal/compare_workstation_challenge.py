"""Compare a fresh workstation challenge run with the recorded baseline."""

import argparse
import hashlib
import json
from pathlib import Path


DATASET_KEY = "bilingual-workstation-challenge-v1"


def load_json(path):
    return json.loads(path.read_bytes())


def index_results(rows, cases):
    indexed = {}
    for row in rows:
        case_id = row["id"]
        if case_id in indexed or case_id not in cases:
            raise ValueError(f"Duplicate or unexpected case: {case_id}")
        matched = row["exact_match"]
        if type(matched) is not bool or (matched and row["outcome"] != "completed"):
            raise ValueError(f"Inconsistent exact-match status: {case_id}")
        for field in ("language", "category"):
            if field in row and row[field] != cases[case_id][field]:
                raise ValueError(f"Inconsistent {field}: {case_id}")
        indexed[case_id] = row
    if indexed.keys() != cases.keys():
        raise ValueError("Run does not contain exactly the frozen set of cases")
    return indexed


def compare(dataset_path, archive_path, candidate_path=None):
    dataset = load_json(dataset_path)
    if dataset["dataset"] != f"synthetic-procurement-{DATASET_KEY}":
        raise ValueError("Select the frozen workstation challenge dataset")
    cases = {row["id"]: row for row in dataset["cases"]}
    if len(cases) != len(dataset["cases"]):
        raise ValueError("Duplicate case in the frozen dataset")
    archive = load_json(archive_path)
    quality = archive["quality"][DATASET_KEY]
    baseline_run, = quality["runs"]
    baseline = index_results(baseline_run["cases"], cases)
    candidate = None
    if candidate_path is not None:
        report = load_json(candidate_path)
        digest = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
        if report["dataset"] != dataset["dataset"] or report["dataset_sha256"] != digest:
            raise ValueError("Candidate dataset does not match the frozen dataset bytes")
        candidate = index_results(report["cases"], cases)

    criteria = quality["criteria"]
    print("| Language | Category | Baseline exact | Candidate exact |")
    print("| --- | --- | ---: | ---: |")
    passes = candidate is not None
    for language in ("en", "ar"):
        for category, required in (
            ("all", criteria["minimum_exact_matches_each_language"]),
            ("citation", criteria["required_citations_each_language"]),
            ("abstention", criteria["required_abstention_each_language"]),
        ):
            ids = [
                key for key, case in cases.items()
                if case["language"] == language
                and (category == "all" or case["category"] == category)
            ]
            if not ids or required > len(ids):
                raise ValueError(f"Invalid gate scope: {language}/{category}")
            before = sum(baseline[key]["exact_match"] for key in ids)
            after = "Pending"
            if candidate is not None:
                matched = sum(candidate[key]["exact_match"] for key in ids)
                passes = passes and matched >= required and all(
                    candidate[key]["outcome"] == "completed" for key in ids
                )
                after = f"{matched}/{len(ids)}"
            print(f"| {language} | {category} | {before}/{len(ids)} | {after} |")

    if candidate is not None:
        for key in cases:
            if baseline[key]["exact_match"] != candidate[key]["exact_match"]:
                change = "recovered" if candidate[key]["exact_match"] else "regressed"
                print(f"- {key}: {change}")
    print(f"\nCandidate quality gate: {('met' if passes else 'missed') if candidate else 'pending'}")


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", nargs="?", type=Path)
    parser.add_argument("--dataset", type=Path, default=root / "evaluation" / f"{DATASET_KEY}.json")
    parser.add_argument("--archive", type=Path, default=root / "evidence" / "rtx3080-workstation-2026-12-04.json")
    args = parser.parse_args()
    try:
        compare(args.dataset, args.archive, args.candidate)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Comparison error: {error}\n")


if __name__ == "__main__":
    main()
