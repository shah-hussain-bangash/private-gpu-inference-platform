"""Frozen, count-based bilingual release policy with an independent held-out review gate."""

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

from rehearsal.evaluate import PROMPT_VARIANTS, load_dataset
from rehearsal.release_gate import assess


ROOT = Path(__file__).resolve().parents[1]


def prompt_digest(variant):
    return sha256(json.dumps(PROMPT_VARIANTS[variant], sort_keys=True).encode()).hexdigest()


def load_contract(root=ROOT):
    policy_bytes = (root / "evaluation/workstation-quality-policy-v1.json").read_bytes()
    freeze_bytes = (root / "evaluation/candidate-freeze-v1.json").read_bytes()
    policy, freeze = json.loads(policy_bytes), json.loads(freeze_bytes)
    if freeze["status"] != "frozen" or freeze["policy_sha256"] != sha256(policy_bytes).hexdigest():
        raise ValueError("Quality policy changed after candidate freeze.")
    if freeze["prompt_rules_sha256"] != prompt_digest(freeze["candidate"]):
        raise ValueError("Candidate prompt changed after freeze. Create a new version and evaluation cycle.")
    heldout_path = root / "evaluation/bilingual-heldout-v2.json"
    dataset = json.loads(heldout_path.read_bytes())
    if dataset["provenance"]["candidate_freeze_sha256"] != sha256(freeze_bytes).hexdigest():
        raise ValueError("Held-out corpus is not linked to this candidate freeze.")
    if datetime.fromisoformat(dataset["provenance"]["created_at"]) < datetime.fromisoformat(freeze["frozen_at"]):
        raise ValueError("Held-out corpus predates the frozen candidate.")
    return policy, freeze


def require_review(root=ROOT):
    load_contract(root)
    review = json.loads((root / "evaluation/heldout-review-v2.json").read_bytes())
    digest = sha256((root / "evaluation/bilingual-heldout-v2.json").read_bytes()).hexdigest()
    if (review.get("status") != "approved" or review.get("dataset_sha256") != digest
        or review.get("reviewed_pair_count") != 30 or not review.get("independent_reviewer")
        or not review.get("review_reference") or not review.get("reviewed_at")):
        raise ValueError("Independent label review is pending or does not match the exact 30-pair corpus.")
    return review


def compare_reports(baseline, candidate, *, dataset_path, criteria, revision, baseline_variant, candidate_variant):
    _, digest, cases = load_dataset(dataset_path)
    for report, variant in ((baseline, baseline_variant), (candidate, candidate_variant)):
        # Existing strict validator reconstructs all tallies and validates every frozen case.
        assess(report, dataset_path=dataset_path, revision=revision, environment="gpu-model-synthetic",
               max_output_tokens=16, minima={"en": "1", "ar": "1"})
        if report.get("prompt_variant") != variant or report.get("prompt_rules_sha256") != prompt_digest(variant):
            raise ValueError("The report prompt policy does not match its declared variant.")
        # Workstation runs retain synthetic outputs. Re-score these rather than
        # accepting mutually consistent but incorrect flags and summary counts.
        expected = {case["id"]: case["expected"] for case in cases}
        for row in report["cases"]:
            if "synthetic_observed_output" not in row:
                raise ValueError("Workstation decisions require a retained synthetic output for every case.")
            output = row["synthetic_observed_output"]
            if output is not None and not isinstance(output, str):
                raise ValueError("Synthetic output must be text or null for an incomplete request.")
            completed = row["outcome"] == "completed"
            if completed and output is None:
                raise ValueError("A completed request must retain its synthetic output.")
            matched = completed and output.strip() == expected[row["id"]]
            if row["exact_match"] != matched:
                raise ValueError("Exact-match flag disagrees with the retained synthetic output.")
    before = {row["id"]: row for row in baseline["cases"]}
    after = {row["id"]: row for row in candidate["cases"]}
    groups = {}
    passed = True
    for language in ("en", "ar"):
        ids = [case["id"] for case in cases if case["language"] == language]
        if len(ids) != criteria["cases_each_language"]:
            raise ValueError("Case count differs from the frozen release policy.")
        checks = {"all": (ids, criteria["minimum_matches_each_language"])}
        for category in ("citation", "abstention"):
            checks[category] = ([case["id"] for case in cases if case["language"] == language and case["category"] == category],
                                criteria[f"required_{category}_matches_each_language"])
        groups[language] = {}
        for category, (selected, required) in checks.items():
            complete = all(after[key]["outcome"] == "completed" for key in selected)
            baseline_complete = all(before[key]["outcome"] == "completed" for key in selected)
            matched = sum(after[key]["exact_match"] for key in selected)
            group_passed = bool(selected) and complete and baseline_complete and matched >= required
            passed = passed and group_passed
            groups[language][category] = {"cases": len(selected), "baseline_matches": sum(before[key]["exact_match"] for key in selected),
                                         "candidate_matches": matched, "required_matches": required,
                                         "all_completed": complete, "baseline_all_completed": baseline_complete, "passed": group_passed}
    regressions = [key for key in before if before[key]["exact_match"] and not after[key]["exact_match"]]
    recoveries = [key for key in before if not before[key]["exact_match"] and after[key]["exact_match"]]
    if criteria.get("no_regressions_on_baseline_correct_cases") and regressions:
        passed = False
    return {"dataset_sha256": digest, "passed": passed, "by_language": groups,
            "regressed_cases": regressions, "recovered_cases": recoveries}


def decision(suite, root=ROOT):
    policy, freeze = load_contract(root)
    revision = suite["git_revision"]
    runs = {}
    for item in suite["runs"]:
        key = (item["dataset"], item["prompt_variant"])
        if key in runs:
            raise ValueError("Duplicate dataset/prompt runs are ambiguous; provide one complete comparison.")
        runs[key] = item
    candidate = freeze["candidate"]
    baseline = policy["comparison_baseline"]
    result = {"policy": policy["policy"], "policy_sha256": freeze["policy_sha256"],
              "candidate_prompt_sha256": freeze["prompt_rules_sha256"], "git_revision": revision, "gates": {}}
    for name, filename in (("challenge", "bilingual-workstation-challenge-v1.json"), ("heldout", "bilingual-heldout-v2.json")):
        path = root / "evaluation" / filename
        dataset_name = json.loads(path.read_bytes())["dataset"]
        if name == "heldout":
            try:
                require_review(root)
            except ValueError as error:
                result["gates"][name] = {"passed": False, "status": "pending-independent-review", "detail": str(error)}
                continue
        key_base, key_candidate = (dataset_name, baseline), (dataset_name, candidate)
        if key_base not in runs or key_candidate not in runs:
            result["gates"][name] = {"passed": False, "status": "pending-measurement"}
            continue
        result["gates"][name] = compare_reports(runs[key_base], runs[key_candidate], dataset_path=path,
            criteria=policy[name], revision=revision, baseline_variant=baseline, candidate_variant=candidate)
    result["gates"]["source_integrity"] = {"passed": suite.get("source_unchanged") is True}
    from rehearsal.workstation_provenance import final_provenance_gates
    result["gates"].update(final_provenance_gates(suite, policy, root))
    result["decision"] = "allow-local-quality" if all(item["passed"] for item in result["gates"].values()) else "block"
    result["production_acceptance"] = "not established"
    return result


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    args = parser.parse_args()
    try:
        result = decision(json.loads(args.suite.read_bytes()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        parser.exit(2, f"Invalid workstation evidence: {error}\n")
    print(json.dumps(result, indent=2))
    return int(result["decision"] != "allow-local-quality")


if __name__ == "__main__":
    raise SystemExit(main())
