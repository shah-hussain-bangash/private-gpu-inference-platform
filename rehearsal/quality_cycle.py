"""Check bilingual serving quality and optionally run a guarded synthetic canary release."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path

import httpx
from pydantic import TypeAdapter

from platform_local.managed_gateway import Name
from platform_local.vllm_backend import validated_origin
from rehearsal.evaluate import CATEGORIES, LANGUAGES, meets_quality_threshold, parse_threshold
from rehearsal.evidence_json import strict_loads
from rehearsal.release_gate import add_category_threshold_options, configured_category_minima
from rehearsal.workload_smoke import run_workload
from rehearsal.workload_journal import new_journal_directory


def positive_threshold(value):
    minimum = parse_threshold(str(value))
    if minimum <= 0:
        raise ValueError("Require positive quality criteria.")
    return minimum


def score(report, minima, expected_revision=None, *, allow_mixed=False, category_minima=None):
    if not isinstance(minima, dict) or set(minima) != LANGUAGES:
        raise ValueError("Require both English and Arabic quality criteria.")
    minima = {lang: positive_threshold(value) for lang, value in minima.items()}
    category_minima = {} if category_minima is None else category_minima
    if not isinstance(category_minima, dict) or set(category_minima) - CATEGORIES:
        raise ValueError("Unknown category quality criteria.")
    category_minima = {key: positive_threshold(value) for key, value in category_minima.items()}
    if not isinstance(report, dict) or not isinstance(report.get("requests"), list):
        raise ValueError("Require a quality request list.")
    for row in report["requests"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid quality request row.")
        language, category = row.get("language"), row.get("category")
        if (not isinstance(language, str) or language not in LANGUAGES
                or (category is not None and (not isinstance(category, str) or category not in CATEGORIES))):
            raise ValueError("Unknown request language or category.")
        status, matched = row.get("http_status"), row.get("exact_match")
        outcome = row.get("outcome")
        if outcome is not None and (not isinstance(outcome, str) or outcome not in {
                "completed", "transport_error", "http_error", "invalid_response"}):
            raise ValueError("Invalid request outcome.")
        transport = status is None and outcome == "transport_error" and matched is False
        if (not transport and (type(status) is not int or not 100 <= status <= 599)
                or type(matched) is not bool or (matched and (status != 200 or outcome not in (None, "completed")))
                or (outcome == "transport_error" and status is not None)
                or (outcome in ("completed", "invalid_response") and status != 200)
                or (outcome == "http_error" and (status is None or status == 200))):
            raise ValueError("Invalid request outcome or exact-match result.")
        if any(row.get(key) is not None and not isinstance(row[key], str)
               for key in ("request_id", "serving_revision")):
            raise ValueError("Invalid request receipt or serving revision.")

    def grade(rows, minimum):
        minimum = parse_threshold(str(minimum))
        matched = sum(row["exact_match"] for row in rows)
        return {"matched": matched, "attempted": len(rows),
                "completed": sum(row["http_status"] == 200 and row.get("outcome") in (None, "completed") for row in rows),
                "minimum": float(minimum), "minimum_exact_match": str(minimum),
                "passed": bool(rows) and meets_quality_threshold(matched, len(rows), minimum) and all(
                    row["http_status"] == 200 and row.get("outcome") in (None, "completed")
                    and row["request_id"] and row["serving_revision"]
                    and (expected_revision is None or row["serving_revision"] == expected_revision)
                    for row in rows
                )}

    requests = report["requests"]
    by_language = {lang: grade([row for row in requests if row["language"] == lang], minimum)
                   for lang, minimum in minima.items()}
    revisions = sorted({row["serving_revision"] for row in requests if row["serving_revision"]})
    by_revision = {}
    category_minima = category_minima or {}

    def grade_categories(rows, *, observed_only=False):
        scores = {}
        for category, minimum in category_minima.items():
            task = {}
            for lang in minima:
                samples = [row for row in rows if row.get("category") == category and row["language"] == lang]
                if samples or not observed_only:
                    task[lang] = grade(samples, minimum)
            scores[category] = task
        return scores

    by_category = grade_categories(requests)
    categories_by_revision = {}
    if allow_mixed:
        for revision in revisions:
            samples = [row for row in requests if row["serving_revision"] == revision]
            by_revision[revision] = {lang: grade([row for row in samples if row["language"] == lang], minima[lang])
                                     for lang in sorted({row["language"] for row in samples})}
            if category_minima:
                categories_by_revision[revision] = grade_categories(samples, observed_only=True)
    passed = (
        bool(revisions) and (allow_mixed or len(revisions) == 1)
        and all(row["passed"] for row in by_language.values())
        and all(row["passed"] for languages in by_revision.values() for row in languages.values())
        and all(row["passed"] for languages in by_category.values() for row in languages.values())
        and all(row["passed"] for categories in categories_by_revision.values()
                for languages in categories.values() for row in languages.values())
    )
    return {"dataset_sha256": report["dataset_sha256"], "by_language": by_language, "by_revision": by_revision,
            "by_category": by_category, "categories_by_revision": categories_by_revision,
            "serving_revisions": revisions, "passed": passed}


async def confirm_rollback(client, action, revision, generation):
    result = {"rollback_http_status": None, "rolled_back": False,
              "rollback_confirmation": "unavailable"}
    if type(generation) is not int or generation < 0:
        result["rollback_confirmation"] = "invalid_generation"
        return result

    def matches(state):
        return (isinstance(state, dict) and state.get("active") == revision
                and type(state.get("generation")) is int and state["generation"] == generation + 1
                and "canary" in state and state["canary"] is None)

    try:
        response = await action("rollback", revision, generation)
        result["rollback_http_status"] = response.status_code
        if not response.is_success:
            result["rollback_confirmation"] = "http_rejected"
            return result
        if not matches(strict_loads(response.text)):
            result["rollback_confirmation"] = "response_mismatch"
            return result
        observed = (await client.get("/internal/releases", timeout=20)).raise_for_status()
        if not matches(strict_loads(observed.text)):
            result["rollback_confirmation"] = "state_mismatch"
            return result
        result.update(rolled_back=True, rollback_confirmation="confirmed")
    except (httpx.HTTPError, ValueError):
        # A lost response may follow a committed transition: never retry or claim restoration.
        pass
    return result


def checked_control_state(value):
    if (not isinstance(value, dict) or not isinstance(value.get("active"), str) or not value["active"]
            or type(value.get("generation")) is not int or not 0 <= value["generation"] < 2**63
            or "canary" not in value or value["canary"] is not None
            or (value.get("approval") is not None and not isinstance(value["approval"], dict))):
        raise ValueError("Invalid release control state.")
    return value


def promotion_state_matches(value, candidate, previous, generation):
    state = checked_control_state(value)
    return (state["active"] == candidate and state["generation"] == generation
            and state.get("previous") == previous and "approval" in state and state["approval"] is None)


async def release(client, workload, candidate, minima, *, category_minima=None, journal_directory=None):
    journals = new_journal_directory(journal_directory)

    async def collect(phase):
        options = {"journal_path": journals / (phase + ".jsonl")} if journals is not None else {}
        return await run_workload(workload, **options)

    initial = (await client.get("/internal/releases")).raise_for_status()
    current = checked_control_state(strict_loads(initial.text))
    if current.get("canary_max_percent"):
        raise ValueError("Use the staged rollout controls when percentage routing is enabled.")
    if current["active"] == candidate:
        raise ValueError("Choose an inactive candidate.")
    baseline = score(await collect("baseline"), minima, current["active"], category_minima=category_minima)
    if not baseline["passed"]:
        return {"passed": False, "phase": "baseline", "quality": baseline}

    async def action(verb, revision, generation):
        return await client.post("/internal/releases/" + verb, json={"revision": revision},
                                 headers={"X-Release-Generation": str(generation)}, timeout=920)

    try:
        validation = await action("validate", candidate, current["generation"])
        payload = strict_loads(validation.text)
        if not isinstance(payload, dict) or not isinstance(payload.get("validation"), dict):
            raise ValueError("Invalid validation receipt.")
        detail = payload["validation"]
        state = checked_control_state(payload.get("state"))
        generation = current["generation"] + 1 + int(bool(current.get("approval")))
        if (state["active"] != current["active"] or state["generation"] != generation
                or detail.get("revision") != candidate):
            raise ValueError("Inconsistent validation receipt.")
        if validation.status_code == 422 and detail.get("passed") is False and state.get("approval") is None:
            return {"passed": False, "phase": "candidate", "validation": detail}
        validation.raise_for_status()
        if (detail.get("passed") is not True or not isinstance(state.get("approval"), dict)
                or json.dumps(state["approval"], sort_keys=True) != json.dumps(detail, sort_keys=True)):
            raise ValueError("Validation approval is missing or inconsistent.")
    except (httpx.HTTPError, ValueError):
        return {"passed": False, "phase": "candidate", "error": "validation_receipt_invalid_or_unavailable",
                "state_requires_inspection": True}
    try:
        response = (await action("promote", candidate, generation)).raise_for_status()
        promoted = strict_loads(response.text)
        if not promotion_state_matches(promoted, candidate, current["active"], generation + 1):
            raise ValueError("Inconsistent promotion receipt.")
        observed = (await client.get("/internal/releases", timeout=20)).raise_for_status()
        if not promotion_state_matches(strict_loads(observed.text), candidate, current["active"], generation + 1):
            raise ValueError("Promotion state is not confirmed.")
    except (httpx.HTTPError, ValueError):
        # The transition may have committed. Do not retry or guess a rollback generation.
        return {"passed": False, "phase": "promotion", "error": "promotion_state_unconfirmed",
                "state_requires_inspection": True}
    try:
        quality = score(await collect("post-promotion"), minima, candidate, category_minima=category_minima)
    except (httpx.HTTPError, ValueError, KeyError, OSError):
        quality = {"passed": False, "error": "post_promotion_probe_unavailable"}
    if quality["passed"]:
        return {"passed": True, "phase": "post-promotion", "quality": quality,
                "generation": promoted["generation"]}
    rollback = await confirm_rollback(client, action, current["active"], promoted["generation"])
    return {"passed": False, "phase": "post-promotion", "quality": quality, **rollback}


async def run(args):
    origin = validated_origin(args.origin)
    if not origin.startswith("https://") and not args.fixture:
        raise ValueError("Use an approved HTTPS gateway for staging.")
    minima = {lang: positive_threshold(getattr(args, "minimum_" + lang))
              for lang in ("en", "ar")}
    category_minima = {category: parse_threshold(value) for category, value in configured_category_minima(args).items()}
    app_token = os.environ["LOCAL_GATEWAY_TOKEN"]
    if not app_token or min(*minima.values(), *category_minima.values()) <= 0:
        raise ValueError("Supply an enrolled workload credential and positive bilingual thresholds.")
    async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=20,
                                 headers={"Authorization": "Bearer " + app_token}) as workload:
        if args.candidate:
            candidate = TypeAdapter(Name).validate_python(args.candidate)
            operator = os.environ["LOCAL_RELEASE_TOKEN"]
            if not operator or operator == app_token:
                raise ValueError("Supply an independent release-operator credential.")
            async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=20,
                                         headers={"Authorization": "Bearer " + operator}) as client:
                result = await release(client, workload, candidate, minima, category_minima=category_minima,
                                       journal_directory=getattr(args, "journal_directory", None))
        else:
            journals = new_journal_directory(getattr(args, "journal_directory", None))
            options = {"journal_path": journals / "observation.jsonl"} if journals is not None else {}
            result = score(await run_workload(workload, **options), minima, allow_mixed=True,
                           category_minima=category_minima)
    return {"recorded_at": datetime.now(timezone.utc).isoformat(), "synthetic": True, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--minimum-en", required=True)
    parser.add_argument("--minimum-ar", required=True)
    add_category_threshold_options(parser)
    parser.add_argument("--candidate", help="Validate and promote this inactive candidate, with guarded rollback on probe failure.")
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--journal-directory", type=Path, help="New local phase-journal directory outside the checkout.")
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except (OSError, ValueError, KeyError, httpx.HTTPError) as error:
        parser.exit(2, f"Quality run did not complete ({type(error).__name__}). Inspect current release state before retrying.\n")
    print(json.dumps(result))
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
