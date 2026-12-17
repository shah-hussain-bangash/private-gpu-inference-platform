"""Frozen, count-based bilingual release policy with an independent held-out review gate."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re

from rehearsal.evaluate import PROMPT_VARIANTS, load_dataset
from rehearsal.evidence_json import strict_loads
from rehearsal.release_gate import assess


ROOT = Path(__file__).resolve().parents[1]


def prompt_digest(variant):
    return sha256(json.dumps(PROMPT_VARIANTS[variant], sort_keys=True).encode()).hexdigest()


def baseline_prompt_reference(policy, root=ROOT):
    reference = 'evidence/quality-serving-recovery.json'
    try:
        raw = (root/reference).read_bytes()
        suite = json.loads(raw)
        if not isinstance(suite,dict) or not isinstance(suite.get('runs'),list):
            raise ValueError('Invalid archived baseline.')
        runs = [row for row in suite['runs'] if isinstance(row,dict)
                and row.get('prompt_variant') == policy['comparison_baseline']]
        digests = [row.get('prompt_rules_sha256') for row in runs]
        revision = suite.get('git_revision')
        if (not digests or any(not isinstance(value,str) or not re.fullmatch(r'[a-f0-9]{64}',value) for value in digests)
            or len(set(digests)) != 1 or not isinstance(revision,str) or not re.fullmatch(r'[a-f0-9]{40}',revision)):
            raise ValueError('Invalid archived baseline.')
        return {'reference':reference,'reference_sha256':sha256(raw).hexdigest(),
                'measurement_git_revision':revision,'prompt_variant':policy['comparison_baseline'],
                'prompt_rules_sha256':digests[0],'archived_runs':len(runs)}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        raise ValueError('Archived baseline prompt evidence is missing or inconsistent.') from None


def require_baseline_prompt(policy, root=ROOT):
    reference = baseline_prompt_reference(policy,root)
    if prompt_digest(policy['comparison_baseline']) != reference['prompt_rules_sha256']:
        raise ValueError('Baseline prompt differs from the archived comparison; record a new comparison cycle.')
    return reference


def baseline_prompt_gate(suite, policy, root=ROOT):
    try:
        reference = baseline_prompt_reference(policy,root)
        matches = prompt_digest(policy['comparison_baseline']) == reference['prompt_rules_sha256']
        canonical = lambda value: json.dumps(value,sort_keys=True,separators=(',', ':'),allow_nan=False)
        captured = canonical(suite.get('baseline_prompt_reference')) == canonical(reference)
        return {'passed':matches and captured,'current_prompt_matches_archive':matches,
                'captured_reference_matches':captured,**reference}
    except (ValueError,TypeError,KeyError):
        return {'passed':False,'status':'missing-or-inconsistent-baseline-prompt-evidence'}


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


def aware_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Review evidence requires a timezone-aware timestamp.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError('Review evidence requires a timezone-aware timestamp.') from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Review evidence requires a timezone-aware timestamp.")
    return parsed


def require_review(root=ROOT, *, not_after=None):
    policy, _ = load_contract(root)
    review = json.loads((root / "evaluation/heldout-review-v2.json").read_bytes())
    raw = (root / "evaluation/bilingual-heldout-v2.json").read_bytes()
    digest = sha256(raw).hexdigest()
    required = policy['heldout']['cases_each_language']
    if (not isinstance(review, dict) or type(review.get('schema_version')) is not int or review['schema_version'] != 1
        or review.get("status") != "approved" or review.get("dataset_sha256") != digest
        or any(type(review.get(key)) is not int or review[key] != required
               for key in ('reviewed_pair_count','required_pair_count'))
        or any(not isinstance(review.get(key), str) or not review[key].strip()
               for key in ('independent_reviewer','review_reference'))):
        raise ValueError("Independent label review is pending or does not match the exact 30-pair corpus.")
    reviewed = aware_timestamp(review.get('reviewed_at'))
    created = aware_timestamp(json.loads(raw)['provenance']['created_at'])
    limit = not_after if not_after is not None else datetime.now(timezone.utc)
    if reviewed < created or reviewed > limit:
        raise ValueError('Independent label review timestamp is outside the corpus-to-run review window.')
    try:
        json.dumps(review, allow_nan=False)
    except ValueError:
        raise ValueError('Independent label review contains invalid numeric metadata.') from None
    return review


def review_capture_gate(suite, root=ROOT):
    try:
        expected = require_review(root)
        canonical = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
        digest = sha256(canonical(expected).encode()).hexdigest()
        matches = canonical(suite.get('label_review')) == canonical(expected)
        before_start = aware_timestamp(expected['reviewed_at']) <= aware_timestamp(suite.get('started_at'))
        return {'passed':matches and before_start, 'status':'matched' if matches and before_start else 'mismatch-or-review-after-start',
                'approved_review_semantic_sha256':digest}
    except (ValueError, TypeError):
        return {'passed':False, 'status':'pending-or-invalid-review-capture'}


def validate_traced_report(report, *, dataset_path, revision, variant):
    _, _, cases = load_dataset(dataset_path)
    # Reconstruct tallies and validate provenance; a returned block is not invalid evidence.
    assess(report, dataset_path=dataset_path, revision=revision, environment="gpu-model-synthetic",
           max_output_tokens=16, minima={"en": "1", "ar": "1"})
    if report.get("prompt_variant") != variant or report.get("prompt_rules_sha256") != prompt_digest(variant):
        raise ValueError("The report prompt policy does not match its declared variant.")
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


def compare_reports(baseline, candidate, *, dataset_path, criteria, revision, baseline_variant, candidate_variant):
    _, digest, cases = load_dataset(dataset_path)
    for report, variant in ((baseline, baseline_variant), (candidate, candidate_variant)):
        validate_traced_report(report, dataset_path=dataset_path, revision=revision, variant=variant)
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
    result["gates"]["label_review_capture"] = review_capture_gate(suite, root)
    result['gates']['baseline_prompt_identity'] = baseline_prompt_gate(suite,policy,root)
    from rehearsal.generation_provenance import generation_gate
    result['gates']['generation_observations'] = generation_gate(suite,policy,freeze,root)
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
        result = decision(strict_loads(args.suite.read_bytes()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        parser.exit(2, "Invalid workstation evidence: input could not be verified.\n")
    print(json.dumps(result, indent=2))
    return int(result["decision"] != "allow-local-quality")


if __name__ == "__main__":
    raise SystemExit(main())
