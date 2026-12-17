"""Review attributable private GPU and managed hosting results."""

import argparse
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from rehearsal.evidence_json import strict_loads
from rehearsal.release_gate import meets_quality_threshold


def number(value, name, *, positive=False):
    try:
        converted = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError(f"{name} must be numeric.") from error
    if not converted.is_finite() or converted < 0 or (positive and converted == 0):
        raise ValueError(f"{name} must be finite and within range.")
    return converted


def canonical_decimal(value):
    sign, digits, exponent = value.as_tuple()
    digits = list(digits)
    while len(digits) > 1 and digits[-1] == 0:
        digits.pop()
        exponent += 1
    return str(Decimal((sign, tuple(digits), exponent)))


def profile_shape(profiles):
    return [
        (p["run_label"], p["workload"], p["requests"], p["concurrency"], sum(p["warmup_outcomes"].values()),
         tuple(p["exact_match"][language]["attempted"] for language in ("en", "ar")))
        for p in profiles
    ]


def load_answers_correct(profile):
    if not isinstance(profile, dict):
        raise ValueError("Expected a load profile object.")
    requests, concurrency = profile.get("requests"), profile.get("concurrency")
    if (type(requests) is not int or type(concurrency) is not int
            or not 1 <= concurrency <= requests):
        raise ValueError("Load request/concurrency counts must be positive integers within range.")
    outcomes = profile.get("outcomes")
    if (not isinstance(outcomes, dict) or not outcomes
            or any(not isinstance(key, str) or not key or type(value) is not int or value < 0
                   for key, value in outcomes.items())
            or sum(outcomes.values()) != requests):
        raise ValueError("Load outcome counts must account for every request.")
    exact = profile.get("exact_match")
    if not isinstance(exact, dict) or set(exact) != {"en", "ar"}:
        raise ValueError("Require recorded English and Arabic load-probe counts.")
    attempted, matched = 0, 0
    for row in exact.values():
        if (not isinstance(row, dict) or type(row.get("attempted")) is not int
                or type(row.get("matched")) is not int or not 0 <= row["matched"] <= row["attempted"]):
            raise ValueError("Invalid load-probe answer counts.")
        attempted += row["attempted"]
        matched += row["matched"]
    if attempted != requests or matched > outcomes.get("completed", 0):
        raise ValueError("Load-probe counts disagree with request outcomes.")
    return matched == requests


def load_performance_interval(profile):
    """Intersect possible durations under benchmark elapsed/rate/latency rounding."""
    elapsed = number(profile.get("elapsed_seconds"), "Profile elapsed time", positive=True)
    rate = number(profile.get("successful_requests_per_second"), "Profile completed throughput")
    completed = Decimal(profile["outcomes"].get("completed", 0))
    lower = max(Decimal(0), elapsed - Decimal("0.00005"))
    upper = elapsed + Decimal("0.00005")
    if completed == 0:
        if rate != 0:
            raise ValueError("A profile without completions must report zero throughput.")
    else:
        lower = max(lower, completed / (rate + Decimal("0.0005")))
        if rate > Decimal("0.0005"):
            upper = min(upper, completed / (rate - Decimal("0.0005")))
    latencies = {}
    for field in ("p95_time_to_first_delta_ms", "p95_completion_ms"):
        value = profile.get(field)
        if value is None:
            continue
        if completed == 0:
            raise ValueError("A profile without completions cannot report completed-request latency.")
        latency = number(value, "Profile p95 latency")
        latencies[field] = latency
        lower = max(lower, max(Decimal(0), latency - Decimal("0.0005")) / 1000)
    if (len(latencies) == 2
            and latencies["p95_time_to_first_delta_ms"] > latencies["p95_completion_ms"]):
        raise ValueError("First delta p95 cannot exceed completion p95 for the same completed requests.")
    if lower > upper:
        raise ValueError("Profile counts, duration, throughput and latency disagree beyond capture rounding.")
    return {"minimum_seconds": str(lower), "maximum_seconds": str(upper)}


def inspect_side(session, quality, *, provenance, max_p95, min_throughput):
    if session["provenance"] != provenance or quality["declared_environment"] != "operator-approved-endpoint":
        raise ValueError("Use one private-GPU capture and one approved managed capture. Fixture evidence is excluded.")
    capture_id = session["capture_id"]
    if (
        not re.fullmatch(r"[0-9a-f]{32}", capture_id)
        or not re.fullmatch(r"[0-9a-f]{40}", session["git_revision"])
        or not re.fullmatch(r"[0-9a-f]{64}", quality["dataset_sha256"])
        or quality["declared_capture_id"] != capture_id
        or quality["git_revision"] != session["git_revision"]
    ):
        raise ValueError("Link each quality report to its session capture ID and tested Git revision.")
    if provenance == "operator-selected-gpu" and not session.get("gpu_telemetry"):
        raise ValueError("Private GPU evidence must include device telemetry.")
    profiles = session["profiles"]
    answers_correct = [load_answers_correct(profile) for profile in profiles]
    performance_intervals = [load_performance_interval(profile) for profile in profiles]
    if [p["run_label"] for p in profiles] != ["baseline", "concurrent"]:
        raise ValueError("Require baseline and concurrent profiles, in that order.")
    baseline, concurrent = profiles
    if (
        baseline["concurrency"] != 1 or concurrent["concurrency"] < 2
        or any(p["requests"] < 1 for p in profiles)
    ):
        raise ValueError("Profile request counts or concurrency are invalid.")

    quality_min = number(quality["min_exact_match_each_language"], "Quality threshold", positive=True)
    if quality_min > 1:
        raise ValueError("Quality threshold must be positive and at most 1.")
    budget = quality.get("max_output_tokens", 16)
    if type(budget) is not int or not 1 <= budget <= 128:
        raise ValueError("Quality output token budget must be an integer between 1 and 128.")
    langs = quality["by_language"]
    if not isinstance(langs, dict) or set(langs) != {"en", "ar"} or any(
        not isinstance(row, dict)
        or any(type(row.get(key)) is not int for key in ("matched", "completed", "attempted"))
        or not 0 <= row["matched"] <= row["completed"] <= row["attempted"] or row["attempted"] == 0
        for row in langs.values()
    ):
        raise ValueError("Require valid English and Arabic evaluation counts.")
    quality_ok = all(
        row["completed"] == row["attempted"] and meets_quality_threshold(row["matched"], row["attempted"], quality_min)
        for row in langs.values()
    )
    load_complete = all(p["outcomes"].get("completed", 0) == p["requests"] for p in profiles)
    load_correct = all(answers_correct)
    throughput = number(concurrent["successful_requests_per_second"], "Concurrent throughput")
    latency = concurrent["p95_time_to_first_delta_ms"]
    observed_p95 = number(latency, "Concurrent p95 latency") if latency is not None else None
    latency_ok = observed_p95 is not None and observed_p95 <= max_p95
    total_completed = sum(p["outcomes"].get("completed", 0) for p in profiles)
    return {
        "capture_id": capture_id,
        "model_revision": session["declared_model_revision"],
        "runtime_revision": session["declared_runtime_revision"],
        "bilingual_quality_threshold_met": quality_ok,
        "minimum_exact_match_each_language": canonical_decimal(quality_min),
        "load_completed": load_complete,
        "load_outputs_correct": load_correct,
        "load_performance_consistency": {
            "method": "standard-capture-rounding-v1",
            "possible_profile_elapsed_seconds": performance_intervals,
        },
        "p95_threshold_met": latency_ok,
        "throughput_threshold_met": throughput >= min_throughput,
        "technically_eligible": quality_ok and load_complete and load_correct and latency_ok and throughput >= min_throughput,
        "concurrent_p95_first_delta_ms": latency,
        "concurrent_successful_requests_per_second": concurrent["successful_requests_per_second"],
        "quality_by_language": langs,
        "total_measured_completed": total_completed,
    }


def compare(private, private_quality, managed, managed_quality, *, max_p95, min_throughput):
    max_p95 = number(max_p95, "Maximum p95 latency", positive=True)
    min_throughput = number(min_throughput, "Minimum throughput", positive=True)
    left = inspect_side(
        private, private_quality, provenance="operator-selected-gpu",
        max_p95=max_p95, min_throughput=min_throughput,
    )
    right = inspect_side(
        managed, managed_quality, provenance="operator-declared-managed",
        max_p95=max_p95, min_throughput=min_throughput,
    )
    if (
        private["git_revision"] != managed["git_revision"]
        or private["capture_id"] == managed["capture_id"]
        or profile_shape(private["profiles"]) != profile_shape(managed["profiles"])
        or private_quality["dataset_sha256"] != managed_quality["dataset_sha256"]
        or private_quality.get("max_output_tokens", 16) != managed_quality.get("max_output_tokens", 16)
        or left["minimum_exact_match_each_language"] != right["minimum_exact_match_each_language"]
        or any(private_quality["by_language"][lang]["attempted"]
               != managed_quality["by_language"][lang]["attempted"] for lang in ("ar", "en"))
    ):
        raise ValueError("The runs must share the tested code, workload, load settings, evaluation corpus, output budget and thresholds.")
    scope = None
    normalized_costs = None
    a, b = private.get("declared_session_cost"), managed.get("declared_session_cost")
    if (
        a and b and a["basis"] == b["basis"] == "actual"
        and a["currency"] == b["currency"] and a.get("scope") and a["scope"] == b.get("scope")
        and left["technically_eligible"] and right["technically_eligible"]
    ):
        scope = a["scope"]
        left_cost = number(a["amount"], "Private cost") * 1000 / left["total_measured_completed"]
        right_cost = number(b["amount"], "Managed cost") * 1000 / right["total_measured_completed"]
        normalized_costs = {
            "currency": a["currency"],
            "private": str(round(left_cost, 4)),
            "managed": str(round(right_cost, 4)),
        }
    eligible = [name for name, side in (("private", left), ("managed", right)) if side["technically_eligible"]]
    if len(eligible) == 2:
        if normalized_costs is None:
            status = "both_eligible_cost_unverified"
        elif left_cost == right_cost:
            status = "both_eligible_equal_cost"
        else:
            status = "lower_measured_cost_private" if left_cost < right_cost else "lower_measured_cost_managed"
    else:
        status = f"only_{eligible[0]}_meets_thresholds" if eligible else "neither_meets_thresholds"
    return {
        "schema_version": 1, "status": status, "git_revision": private["git_revision"],
        "dataset_sha256": private_quality["dataset_sha256"],
        "quality_max_output_tokens": private_quality.get("max_output_tokens", 16),
        "max_concurrent_p95_first_delta_ms": str(max_p95),
        "minimum_concurrent_successes_per_second": str(min_throughput),
        "minimum_exact_match_each_language": left["minimum_exact_match_each_language"],
        "private_gpu": left, "managed": right,
        "operator_declared_cost_scope": scope, "cost_per_1000_measured_successes": normalized_costs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("private-session", "private-quality", "managed-session", "managed-quality"):
        parser.add_argument(f"--{option}", required=True, type=Path)
    parser.add_argument("--max-p95-first-delta-ms", required=True)
    parser.add_argument("--min-throughput", required=True)
    args = parser.parse_args()
    try:
        report = compare(
            *(strict_loads(p.read_bytes()) for p in (
                args.private_session, args.private_quality, args.managed_session, args.managed_quality,
            )),
            max_p95=args.max_p95_first_delta_ms, min_throughput=args.min_throughput,
        )
    except (OSError, TypeError, ValueError, KeyError, IndexError, AttributeError):
        parser.exit(2, "Hosting evidence is invalid or mismatched. Check counts, captures and workload settings.\n")
    print(json.dumps(report, indent=2))
    return int(report["status"] == "neither_meets_thresholds")


if __name__ == "__main__":
    raise SystemExit(main())
