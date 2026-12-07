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
from unicodedata import decimal

import httpx

from platform_local.benchmark import sample
from platform_local.vllm_backend import validated_origin


DATASET = Path(__file__).resolve().parents[1] / "evaluation" / "bilingual-v1.json"
DATASETS = {
    "bilingual-v1": DATASET,
    "bilingual-holdout-v1": DATASET.with_name("bilingual-holdout-v1.json"),
    "bilingual-workstation-challenge-v1": DATASET.with_name("bilingual-workstation-challenge-v1.json"),
}
LANGUAGES = {"ar", "en"}
CATEGORIES = {"extraction", "citation", "abstention"}
PROMPT_V1 = (
    "Return exactly one answer and then stop. "
    "For a source citation, return only the source label, such as S9. "
    "Do not return a quotation number, a value from the source, or brackets. "
    "For extraction, return only the requested value or identifier. "
    "Do not add units, currency, punctuation, or explanation. "
    "If evidence is missing or conflicting, return exactly UNKNOWN.\n\n"
)
PROMPT_V2 = (
    "Return exactly one answer. "
    "First identify the requested field and the exact record it refers to. "
    "For a citation, copy only a source label that appears in the evidence "
    "and supports the requested fact. Omit brackets. "
    "For a quantity, return only its ASCII digits. Do not copy a record ID. "
    "For a requested identifier, copy only that identifier as written. "
    "If matching evidence gives a value and no equally authoritative "
    "matching evidence contradicts it, return the value. Agreement is confirmation. "
    "Return UNKNOWN only when matching evidence is missing or unresolved. "
    "Do not explain your answer.\n\n"
)
PROCUREMENT_RULES = {
    "citation": (
        "Find the source that explicitly supports the requested fact for the exact record. "
        "Copy only its full source label without brackets. A mentioned record, suggestion, "
        "or omission is not evidence of the requested fact. "
        "أعد رمز المصدر الكامل دون أقواس، بشرط أن يثبت المعلومة المطلوبة للسجل المحدد. "
        "إذا لم يوجد دليل مؤيد فاكتب UNKNOWN فقط.\n\n"
    ),
    "extraction": (
        "Match the exact record and condition. Copy only the requested value. "
        "For an identifier, copy every letter, digit, and separator. For a quantity, "
        "use only ASCII digits. Use UNKNOWN if the requested value is absent. "
        "حدّد السجل والشرط المطلوبين. انسخ المعرّف كاملاً بحروفه وأرقامه وفواصله، "
        "أو أعد الكمية بالأرقام الإنجليزية فقط.\n\n"
    ),
    "abstention": (
        "First match the requested record and field. Return the requested value when "
        "the matching authoritative records agree, including when they repeat the same value. "
        "Return UNKNOWN only if the value is absent or the evidence conflicts without resolution. "
        "إذا اتفقت السجلات المعتمدة على قيمة الحقل المطلوب للسجل المحدد فأعد القيمة. "
        "اكتب UNKNOWN فقط إذا غابت القيمة أو بقي التعارض دون حل.\n\n"
    ),
}
PROMPT_VARIANTS = {
    "baseline": dict.fromkeys(CATEGORIES, ""),
    "v1": dict.fromkeys(CATEGORIES, PROMPT_V1),
    "v2": dict.fromkeys(CATEGORIES, PROMPT_V2),
    "task-routed": {
        "citation": PROMPT_V1,
        "extraction": PROMPT_V2,
        "abstention": PROMPT_V2,
    },
    "procurement-bilingual": PROCUREMENT_RULES,
}

ANSWER_LABEL = re.compile(r"^(?:answer|الإجابة|الإجابه|الجواب)\s*[:：]\s*", re.IGNORECASE)
OUTER_QUOTES = (('"', '"'), ("'", "'"), ("`", "`"), ("“", "”"), ("«", "»"))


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


def classify_output(observed, expected):
    if observed == expected:
        return "exact"
    candidate = ANSWER_LABEL.sub("", observed).strip()
    for left, right in OUTER_QUOTES:
        if candidate.startswith(left) and candidate.endswith(right) and len(candidate) >= 2:
            candidate = candidate[len(left):-len(right)].strip()
            break
    if expected.isdecimal() and candidate.isdecimal():
        candidate = "".join(str(decimal(char)) for char in candidate)
    return "recognized_format_variant" if candidate == expected else "different_output"


async def evaluate(client, *, label, revision, environment, threshold=None, capture_id=None,
                   trace=False, max_output_tokens=16, dataset_path=DATASET, prompt_variant="baseline"):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Provide a full lowercase Git SHA.")
    if capture_id is not None and not re.fullmatch(r"[0-9a-f]{32}", capture_id):
        raise ValueError("Provide the session report's 32-character capture ID.")
    if trace and environment not in {"cpu-model", "protocol-fixture"}:
        raise ValueError("Output tracing is limited to approved synthetic CPU and protocol fixture runs.")
    if not 1 <= max_output_tokens <= 128:
        raise ValueError("Output token budget must be between 1 and 128.")
    dataset, digest, cases = load_dataset(dataset_path)
    prefixes = PROMPT_VARIANTS[prompt_variant]
    results = []
    groups = defaultdict(Counter)
    for case in cases:
        observed = []
        prompt = prefixes[case["category"]] + case["prompt"]
        language, outcome, _, _, matched = await sample(
            client, (case["language"], prompt, case["expected"]),
            observe_output=observed.append if trace else None,
            max_tokens=max_output_tokens,
        )
        for key in ((language,), (language, case["category"])):
            groups[key].update({
                "attempted": 1, "completed": int(outcome == "completed"),
                "matched": int(outcome == "completed" and matched),
            })
        result = {
            "id": case["id"], "language": language, "category": case["category"],
            "outcome": outcome, "exact_match": outcome == "completed" and matched,
        }
        if trace:
            result.update(
                synthetic_observed_output=observed[0] if observed else None,
                diagnostic=classify_output(observed[0], case["expected"]) if observed else "incomplete",
            )
        results.append(result)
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
    report = {
        "schema_version": 1, "label": label, "git_revision": revision,
        "declared_environment": environment, "dataset": dataset, "dataset_sha256": digest,
        "declared_capture_id": capture_id,
        "max_output_tokens": max_output_tokens,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "min_exact_match_each_language": str(threshold) if threshold is not None else None,
        "status": status, "by_language": by_language, "by_category": by_category, "cases": results,
    }
    if prompt_variant != "baseline":
        report["prompt_variant"] = prompt_variant
        report["prompt_rules_sha256"] = hashlib.sha256(
            json.dumps(prefixes, sort_keys=True).encode("utf-8")
        ).hexdigest()
    if trace:
        report["diagnostics_by_language"] = {
            language: dict(Counter(row["diagnostic"] for row in results if row["language"] == language))
            for language in sorted(LANGUAGES)
        }
    return report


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
            trace=args.trace_synthetic_output, max_output_tokens=args.max_output_tokens,
            dataset_path=DATASETS[args.dataset], prompt_variant=args.prompt_variant,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--label", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--environment", required=True, choices=("protocol-fixture", "cpu-model", "operator-approved-endpoint"))
    parser.add_argument("--min-exact-match")
    parser.add_argument("--capture-id")
    parser.add_argument("--trace-synthetic-output", action="store_true")
    parser.add_argument("--max-output-tokens", type=int, default=16)
    parser.add_argument("--dataset", choices=tuple(DATASETS), default="bilingual-v1")
    parser.add_argument("--prompt-variant", choices=tuple(PROMPT_VARIANTS), default="baseline")
    try:
        report = asyncio.run(run_cli(parser.parse_args()))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Evaluation error: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(report["status"] in {"incomplete_serving", "threshold_missed"})


if __name__ == "__main__":
    raise SystemExit(main())
