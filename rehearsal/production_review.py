"""Build a readiness review from measured evidence and separate operator attestations."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from pydantic import ValidationError

from platform_local.production_evidence import CHECKS, EvidenceCheck, ProductionReview
from rehearsal.compare_hosting import canonical_decimal, compare, inspect_side, number
from rehearsal.evaluate import DATASETS, parse_threshold
from rehearsal.release_gate import add_category_threshold_options, assess, configured_category_minima
from rehearsal.evidence_json import strict_loads


IDENTITY_CHECKS = {
    "upstream_ready", "application_identity_served", "operator_identity_can_read_release",
    "anonymous_denied", "invalid_identity_denied", "application_release_denied", "operator_inference_denied",
}
RESTORE_CHECKS = {"integrity_ok", "foreign_keys_ok", "release_state_preserved"}


def read_file(path: Path | None):
    if path is None:
        return None
    with path.open("rb") as stream:
        raw = stream.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Evidence document exceeds 2 MB.")
    data = strict_loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Evidence must be a JSON object.")
    return data, sha256(raw).hexdigest()


def source_digest(*digests):
    return sha256("".join(digests).encode()).hexdigest()


def metric(checks, key, passed, detail, digest):
    checks[key] = EvidenceCheck(status="passed" if passed else "failed", detail=detail, sha256=digest)


def bound(data, args):
    if data.get("deployment") != args.deployment or data.get("git_revision") != args.revision:
        raise ValueError("Staging and attestation evidence must identify this deployment and Git revision.")


def attestation_row(row):
    if not isinstance(row, dict) or set(row) != {"reviewer", "reference"}:
        raise ValueError("An attestation needs one reviewer and one evidence reference.")
    for key in row:
        if not isinstance(row[key], str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}", row[key]):
            raise ValueError("Use a short reviewer or evidence ID. Keep URLs and credentials out of reports.")
    return row["reviewer"] + " / " + row["reference"]


def build(args) -> ProductionReview:
    return compile_review(args, private=read_file(args.private_session), quality=read_file(args.private_quality),
                          managed=read_file(args.managed_session), managed_quality=read_file(args.managed_quality),
                          recovery=read_file(args.recovery), staging=read_file(args.staging),
                          attestations=read_file(args.attestations))


def compile_review(args, *, private=None, quality=None, managed=None, managed_quality=None,
                   recovery=None, staging=None, attestations=None) -> ProductionReview:
    checks = {name: EvidenceCheck() for name in CHECKS}
    if bool(private) != bool(quality) or bool(managed) != bool(managed_quality):
        raise ValueError("Supply a benchmark session with its linked quality report.")
    if (managed or recovery) and not private:
        raise ValueError("Supply the linked private GPU session before recovery or cost evidence.")

    if private:
        category_minima = configured_category_minima(args)
        operator_minima = {}
        for language, field in (("en", "minimum_english"), ("ar", "minimum_arabic")):
            value = getattr(args, field, None)
            if value is None:
                raise ValueError("Set explicit English and Arabic quality criteria.")
            minimum = parse_threshold(str(value))
            if minimum <= 0:
                raise ValueError("Quality criteria must be positive and at most one.")
            operator_minima[language] = minimum
        quality_policy = {
            "minimum_by_language": {key: canonical_decimal(value) for key, value in operator_minima.items()},
            "category_minima": {key: canonical_decimal(parse_threshold(str(value)))
                                for key, value in category_minima.items()},
        }
        policy_hash = sha256(json.dumps(quality_policy, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        session, session_hash = private
        quality_report, high = quality
        if session["git_revision"] != args.revision:
            raise ValueError("Private GPU session targets a different Git revision.")
        p95_limit = number(args.max_p95_first_delta_ms, "First text target", positive=True)
        throughput_limit = number(args.min_throughput, "Throughput target", positive=True)
        completion_limit = number(args.max_p95_completion_ms, "Completion target", positive=True)
        checks_hash = source_digest(session_hash, high)
        summary = inspect_side(session, quality_report, provenance="operator-selected-gpu",
                               max_p95=p95_limit, min_throughput=throughput_limit)
        telemetry = session["gpu_telemetry"]
        device = telemetry["device"]
        samples = telemetry["sample_count"]
        used = telemetry["observed_peak_memory_used_mib"]
        util = telemetry["observed_peak_utilization_pct"]
        total = device["memory_total_mib"]
        valid = (
            type(samples) is int and samples > 0
            and type(telemetry["sample_errors"]) is int and telemetry["sample_errors"] == 0
            and type(used) is int and type(total) is int and 0 <= used <= total and total > 0
            and type(util) is int and 0 <= util <= 100
            and isinstance(device["model"], str) and bool(device["model"].strip())
        )
        metric(checks, "GPU hardware measurements", valid,
               f"NVIDIA {device['model']} · {samples} in-window samples · peak {used}/{total} MiB · utilization {util}%.",
               session_hash)

        def gate_quality(report):
            minimum = parse_threshold(str(report["min_exact_match_each_language"]))
            if minimum <= 0:
                raise ValueError("Set a positive bilingual quality threshold up to 1.")
            return assess(
                report, dataset_path=DATASETS[args.dataset], revision=args.revision,
                environment="operator-approved-endpoint", max_output_tokens=report["max_output_tokens"],
                minima={lang: max(minimum, operator_minima[lang]) for lang in ("en", "ar")},
                category_minima=category_minima,
            )

        decision = gate_quality(quality_report)
        quality_passed = decision["decision"] == "allow"
        details = []
        score_groups = {"overall": decision["by_language"], **{
            category: decision["by_category"][category] for category in category_minima
        }}
        for group, scores in score_groups.items():
            results = []
            for lang, score in scores.items():
                result = f"{lang.upper()} {score['matched']}/{score['attempted']}"
                if not score["all_requests_completed"] or not score["accuracy_threshold_met"]:
                    result += " (failed)"
                result += f" (min {score['minimum_exact_match']})"
                results.append(result)
            details.append(f"{group.capitalize()} " + ", ".join(results))
        metric(checks, "Bilingual model quality", quality_passed, " · ".join(details), source_digest(high, policy_hash))
        concurrent = session["profiles"][1]
        completion = concurrent["p95_completion_ms"]
        passed = (summary["load_completed"] and summary["load_outputs_correct"]
                  and summary["p95_threshold_met"] and summary["throughput_threshold_met"]
                  and completion is not None and number(completion, "Completion p95") <= completion_limit)
        passed_capacity = passed
        metric(checks, "Capacity targets", passed_capacity,
               f"Concurrent p95 first text {concurrent['p95_time_to_first_delta_ms']} ms · "
               f"completion {completion} ms · {concurrent['successful_requests_per_second']} completed req/s · "
               f"known load answers {'correct' if summary['load_outputs_correct'] else 'incomplete or incorrect'}.", checks_hash)

        if recovery:
            result, digest = recovery
            if result.get("declared_capture_id") != session["capture_id"]:
                raise ValueError("Recovery evidence must reference the private GPU capture ID.")
            duration = result.get("observed_unready_to_success_seconds")
            elapsed = number(duration, "Recovery duration") if duration is not None else None
            checkpoints = result.get("checkpoint_elapsed_seconds", {})
            ordered = [checkpoints.get(name) for name in (
                "baseline_inference_completed", "upstream_unready", "upstream_ready_after_outage",
                "post_outage_inference_completed",
            )]
            coherent = (
                all(type(value) in (int, float) and math.isfinite(value) and value >= 0 for value in ordered)
                and ordered[0] < ordered[1] <= ordered[2] <= ordered[3]
                and elapsed is not None and abs(float(elapsed) - (ordered[3] - ordered[1])) <= .001
            )
            baseline_verified = (result.get("baseline_probe_outcome") == "completed"
                                 and result.get("baseline_probe_exact_match") is True)
            correct_recovery = (result.get("recovery_probe_outcome") == "completed"
                                and result.get("recovery_probe_exact_match") is True)
            deadline_valid = result.get("deadline_exceeded", False) is False
            passed = (
                baseline_verified and result.get("status") == "recovered" and correct_recovery
                and deadline_valid and coherent
                and elapsed <= number(args.max_recovery_seconds, "Recovery target", positive=True)
            )
            detail = ("Baseline answer correctness is missing or failed." if not baseline_verified else
                      "No completed correct post-outage inference was recorded." if not correct_recovery else
                      "Observer deadline was exceeded or its flag is ambiguous." if not deadline_valid else
                      "Recovery checkpoints or duration are inconsistent." if not coherent else
                      f"Observed upstream unready to correct inference: {duration} seconds.")
            metric(checks, "Timed serving recovery", passed, detail, digest)

        if managed:
            managed_report, managed_hash = managed
            managed_eval, eval_hash = managed_quality
            managed_decision = gate_quality(managed_eval)
            managed_quality_passed = managed_decision["decision"] == "allow"
            result = compare(session, quality_report, managed_report, managed_eval,
                             max_p95=p95_limit, min_throughput=throughput_limit)
            digest = source_digest(session_hash, high, managed_hash, eval_hash, policy_hash)
            managed_completion = managed_report["profiles"][1]["p95_completion_ms"]
            valid = (
                quality_passed and managed_quality_passed
                and passed_capacity and result["managed"]["technically_eligible"]
                and managed_completion is not None and number(managed_completion, "Managed completion p95") <= completion_limit
            )
            comparison_detail = result["status"].replace("_", " ").capitalize() + "."
            comparison_detail += (
                f" Operator quality: private {'passed' if quality_passed else 'failed'},"
                f" managed {'passed' if managed_quality_passed else 'failed'}; managed minima "
                + ", ".join(f"{lang.upper()} {score['minimum_exact_match']}"
                            for lang, score in managed_decision["by_language"].items()) + "."
            )
            failed_quality = [
                side for side, passed in (("Private", quality_passed), ("Managed", managed_quality_passed))
                if not passed
            ]
            if failed_quality:
                comparison_detail = (" and ".join(failed_quality) + " hosting failed the bilingual quality policy. "
                                     + comparison_detail)
            metric(checks, "Matched hosting comparison", valid, comparison_detail, digest)
            cost = result["cost_per_1000_measured_successes"]
            costs_valid = cost is not None and valid and all(number(cost[key], "Cost") > 0 for key in ("private", "managed"))
            detail = (
                f"{cost['currency']} per 1,000 successful requests · private {cost['private']} · managed {cost['managed']}."
                if cost is not None else "Comparable attributable costs were not supplied."
            )
            metric(checks, "Attributable cost", costs_valid, detail, digest)

    if staging:
        report, digest = staging
        bound(report, args)
        if report.get("environment") != "operator-approved-staging":
            raise ValueError("CPU fixture reports cannot satisfy staging.")
        identity = report["identity"]
        restore = report["restore"]
        metric(checks, "Staging identity", all(identity.get(key) is True for key in IDENTITY_CHECKS),
               "Gateway authentication, denied callers, operator scope, and upstream readiness checked.", digest)
        metric(checks, "State backup and restore", all(restore.get(key) is True for key in RESTORE_CHECKS),
               f"Separate SQLite restore checked · release generation {restore.get('generation')}.", digest)

    if attestations:
        report, digest = attestations
        bound(report, args)
        for field, key in (("network", "Network isolation"), ("alerting", "Alert delivery")):
            if report.get(field) is not None:
                checks[key] = EvidenceCheck(status="attested", detail=attestation_row(report[field]), sha256=digest)
        signoff = report.get("signoff")
        if signoff is not None:
            roles = ("application", "platform", "operations")
            if not isinstance(signoff, dict) or set(signoff) != set(roles):
                raise ValueError("Require application, platform, and operations sign-off.")
            detail = " · ".join(role.capitalize() + ": " + attestation_row(signoff[role]) for role in roles)
            checks["Operational sign-off"] = EvidenceCheck(status="attested", detail=detail, sha256=digest)
    return ProductionReview(git_revision=args.revision, deployment=args.deployment, checks=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--deployment", required=True)
    parser.add_argument("--dataset", choices=tuple(DATASETS), default="bilingual-holdout-v1")
    add_category_threshold_options(parser)
    parser.add_argument("--minimum-english", help="Explicit quality floor; required with private quality evidence.")
    parser.add_argument("--minimum-arabic", help="Explicit quality floor; required with private quality evidence.")
    for key in ("private-session", "private-quality", "managed-session", "managed-quality", "recovery", "staging", "attestations"):
        parser.add_argument("--" + key, type=Path)
    for key, fallback in (("max-p95-first-delta-ms", "1500"), ("max-p95-completion-ms", "8000"),
                          ("min-throughput", "1"), ("max-recovery-seconds", "60")):
        parser.add_argument("--" + key, default=fallback)
    args = parser.parse_args()
    try:
        report = build(args)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, ValidationError):
        parser.exit(2, "Readiness evidence is invalid or mismatched. Check the documented file formats, revision and capture IDs.\n")
    print(report.model_dump_json(indent=2))
    return int("failed" in report.summary().values())


if __name__ == "__main__":
    raise SystemExit(main())
