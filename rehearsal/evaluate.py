"""Score the frozen bilingual synthetic corpus against a rehearsal gateway."""

import argparse
import asyncio
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, Inexact, InvalidOperation, MAX_EMAX, MIN_EMIN, Rounded, localcontext
from pathlib import Path
from unicodedata import decimal

import httpx

from platform_local.benchmark import sample
from platform_local.vllm_backend import validated_origin
from rehearsal.evidence_json import strict_loads


DATASET = Path(__file__).resolve().parents[1] / "evaluation" / "bilingual-v1.json"
DATASETS = {
    "bilingual-v1": DATASET,
    "bilingual-holdout-v1": DATASET.with_name("bilingual-holdout-v1.json"),
    "bilingual-holdout-cpu-replay-v1": DATASET.with_name("bilingual-holdout-cpu-replay-v1.json"),
    "bilingual-workstation-challenge-v1": DATASET.with_name("bilingual-workstation-challenge-v1.json"),
    "bilingual-heldout-v2": DATASET.with_name("bilingual-heldout-v2.json"),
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
# Targeted revision of task-routed instructions from the reviewed draft PR #12.
# These examples and rules do not contain workstation challenge answers.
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

BILINGUAL_FEWSHOT = {
    "citation": PROMPT_V1 + (
        "A source must positively support the requested fact. Omitting a fact is not support. "
        "A draft or suggestion is not an approval. Match the exact record and field. "
        "The answer is the source label, never the fact's value. "
        "رمز المصدر يختلف عن قيمة المعلومة. اختر المصدر الذي يثبت المطلوب، وليس مصدراً يغفل المعلومة أو مجرد اقتراح.\n"
        "Example: [S5] A draft suggests door P. [S9] An approved order assigns door R. "
        "Question: source for the approved door? Answer: S9\n"
        "مثال: [S5] تقترح المسودة الموقع P. [S9] يعين القرار المعتمد الموقع R. "
        "السؤال: رمز مصدر الموقع المعتمد؟ الجواب: S9\n"
        "Examples are not evidence for the next case. Return one source label without brackets, or UNKNOWN.\n\n"
    ),
    "extraction": PROMPT_V2 + (
        "For an identifier, keep its alphabetic prefix and separator. Do not return just its numeric suffix. "
        "عند طلب رمز أو معرف، انسخه كاملاً بالحروف والشرطة والأرقام، ولا تكتف بالأرقام.\n"
        "Example: Supplier QX-11 offers next-week service; QX-92 offers today. "
        "Requested supplier code for today. Answer: QX-92\n"
        "مثال: المورد QX-11 يخدم الأسبوع القادم والمورد QX-92 يخدم اليوم. "
        "رمز مورد خدمة اليوم؟ الجواب: QX-92\n"
        "Examples are not evidence for the next case. Return only the requested complete identifier or ASCII quantity.\n\n"
    ),
    "abstention": PROMPT_V2 + (
        "A condition asking what to do IF records disagree does not assert that they disagree. "
        "Two matching confirmations support the stated value. "
        "وجود عبارة إذا اختلف السجلان لا يعني أنهما مختلفان. إذا أكد السجلان نفس القيمة فأعدها.\n"
        "Example: Both approved logs confirm 58 washers. Return the count or UNKNOWN if they disagree. Answer: 58\n"
        "مثال: يؤكد السجلان المعتمدان وجود 58 قطعة. أعد العدد أو UNKNOWN إذا اختلفا. الجواب: 58\n"
        "Example: Equally authoritative logs say 21 and 24 for the same count, with no supersession. Answer: UNKNOWN\n"
        "Examples are not evidence for the next case. Return only the supported value or exactly UNKNOWN, with no explanation.\n\n"
    ),
}

# Development-only successor: frozen v1 is untouched and remains the release-policy candidate.
# v1 had an Arabic agreement example but no Arabic unresolved-conflict example.
BILINGUAL_CONFLICT_V2 = {
    **BILINGUAL_FEWSHOT,
    "abstention": BILINGUAL_FEWSHOT["abstention"].replace(
        "Examples are not evidence for the next case.",
        "مثال: يحدد سجلان نهائيان متساويا الحجية رسم الفحص بـ31 و46 دون أن يلغي أحدهما الآخر. الجواب: UNKNOWN\n"
        "Agreement requires the actual values for the same record and field to be identical. "
        "Different unresolved values are a conflict; do not choose the first value. "
        "لا تفترض الاتفاق: قارن القيمتين، وعند اختلافهما دون حسم اكتب UNKNOWN.\n"
        "Examples are not evidence for the next case.",
    ),
}

# Development-only field-selection change; retains v2 abstention and v1 citations.
BILINGUAL_FIELDS_V3 = {
    **BILINGUAL_CONFLICT_V2,
    "extraction": BILINGUAL_CONFLICT_V2["extraction"].replace(
        "Examples are not evidence for the next case.",
        "Requested, reserved, supplier-confirmed, received and accepted quantities are different fields. "
        "Copy the stated value for the requested field; do not default to the first quantity or calculate a remainder. "
        "الكمية المحجوزة تختلف عن الكمية التي أكدها المورد. أعد قيمة الحقل المطلوب كما وردت، وليس أول عدد أو الباقي المحسوب.\n"
        "Example: Order YK-23 reserves 95 units; the supplier confirms 63 units and the rest is pending. "
        "Question: supplier-confirmed quantity? Answer: 63\n"
        "مثال: يحجز الطلب YK-23 عدد 95 قطعة، ويؤكد المورد 63 قطعة والباقي معلق. "
        "السؤال: الكمية التي أكدها المورد؟ الجواب: 63\n"
        "Examples are not evidence for the next case.",
    ),
}

# v3 recovered confirmation but confused accepted with quarantined; retain it as a failed experiment.
BILINGUAL_FIELDS_V4 = {
    **BILINGUAL_FIELDS_V3,
    "extraction": BILINGUAL_FIELDS_V3["extraction"].replace(
        "Examples are not evidence for the next case.",
        "Accepted and quarantined quantities are separate fields. Return the quantity explicitly accepted when asked for accepted. "
        "لا تخلط الكمية المقبولة بالكمية المحجورة أو المرفوضة. أعد العدد الذي قبله تقرير الاستلام عند طلب الكمية المقبولة.\n"
        "Example: A receiving report accepts 42 items and quarantines 17. Accepted quantity? Answer: 42\n"
        "مثال: قبل تقرير الاستلام 42 قطعة ووضع 17 قطعة في الحجر. الكمية المقبولة؟ الجواب: 42\n"
        "Examples are not evidence for the next case.",
    ),
}

PROMPT_VARIANTS = {
    "baseline": dict.fromkeys(CATEGORIES, ""),
    "v1": dict.fromkeys(CATEGORIES, PROMPT_V1),
    "v2": dict.fromkeys(CATEGORIES, PROMPT_V2),
    "procurement-bilingual": PROCUREMENT_RULES,
    "bilingual-fewshot-v1": BILINGUAL_FEWSHOT,
    "bilingual-conflict-v2-dev": BILINGUAL_CONFLICT_V2,
    "bilingual-fields-v3-dev": BILINGUAL_FIELDS_V3,
    "bilingual-fields-v4-dev": BILINGUAL_FIELDS_V4,
    "task-routed": {
        "citation": PROMPT_V1,
        "extraction": PROMPT_V2,
        "abstention": PROMPT_V2,
    },
}

ANSWER_LABEL = re.compile(r"^(?:answer|الإجابة|الإجابه|الجواب)\s*[:：]\s*", re.IGNORECASE)
OUTER_QUOTES = (('"', '"'), ("'", "'"), ("`", "`"), ("“", "”"), ("«", "»"))


def load_dataset(path=DATASET):
    payload = path.read_bytes()
    document = strict_loads(payload)
    if (not isinstance(document, dict)
            or not isinstance(document.get("dataset"), str) or not document["dataset"].strip()
            or not isinstance(document.get("cases"), list) or not document["cases"]):
        raise ValueError("Invalid evaluation dataset.")
    cases = document["cases"]
    ids = set()
    pairs = defaultdict(dict)
    coverage = set()
    for case in cases:
        if (not isinstance(case, dict)
                or any(not isinstance(case.get(key), str)
                       for key in ("id", "language", "category", "prompt", "expected"))):
            raise ValueError("Invalid evaluation dataset.")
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


def meets_quality_threshold(matched, attempted, minimum):
    """Multiply a parsed decimal floor exactly, independent of ambient context."""
    if attempted == 0 or minimum == 0:
        return True
    if matched == 0:
        return False
    with localcontext() as context:
        context.prec = max(28, len(minimum.as_tuple().digits) + len(Decimal(attempted).as_tuple().digits))
        context.Emin = MIN_EMIN
        context.Emax = MAX_EMAX
        context.traps[Inexact] = True
        context.traps[Rounded] = True
        return matched >= minimum * attempted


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
                   trace=False, max_output_tokens=16, dataset_path=DATASET, prompt_variant="baseline", model="local-test"):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Provide a full lowercase Git SHA.")
    if capture_id is not None and not re.fullmatch(r"[0-9a-f]{32}", capture_id):
        raise ValueError("Provide the session report's 32-character capture ID.")
    if trace and environment not in {"cpu-model", "protocol-fixture", "gpu-model-synthetic"}:
        raise ValueError("Output tracing is limited to explicitly synthetic CPU, GPU and protocol fixture runs.")
    if not 1 <= max_output_tokens <= 128:
        raise ValueError("Output token budget must be between 1 and 128.")
    dataset, digest, cases = load_dataset(dataset_path)
    heldout_path = DATASETS["bilingual-heldout-v2"]
    heldout_raw = heldout_path.read_bytes()
    heldout_digest = hashlib.sha256(heldout_raw).hexdigest()
    if (Path(dataset_path).resolve() == heldout_path.resolve()
        or digest == heldout_digest or dataset == json.loads(heldout_raw)['dataset']):
        if digest != heldout_digest:
            raise ValueError('Held-out dataset differs from the frozen corpus.')
        from rehearsal.quality_decision import require_review
        review = require_review()
        if review['dataset_sha256'] != digest:
            raise ValueError('Held-out review does not match the evaluated corpus bytes.')
    prefixes = PROMPT_VARIANTS[prompt_variant]
    results = []
    groups = defaultdict(Counter)
    for case in cases:
        observed = []
        prompt = prefixes[case["category"]] + case["prompt"]
        language, outcome, _, _, matched = await sample(
            client, (case["language"], prompt, case["expected"]),
            observe_output=observed.append if trace else None,
            max_tokens=max_output_tokens, model=model,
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
    elif all(meets_quality_threshold(row["matched"], row["attempted"], threshold) for row in by_language.values()):
        status = "threshold_met"
    else:
        status = "threshold_missed"
    report = {
        "schema_version": 1, "label": label, "git_revision": revision,
        "declared_environment": environment, "dataset": dataset, "dataset_sha256": digest,
        "declared_capture_id": capture_id,
        "max_output_tokens": max_output_tokens, "model": model,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "min_exact_match_each_language": str(threshold) if threshold is not None else None,
        "status": status, "by_language": by_language, "by_category": by_category, "cases": results,
    }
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
            dataset_path=DATASETS[args.dataset], prompt_variant=args.prompt_variant, model=getattr(args, "model", "local-test"),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--label", required=True)
    parser.add_argument("--model", default="local-test")
    parser.add_argument("--revision", required=True)
    parser.add_argument("--environment", required=True, choices=("protocol-fixture", "cpu-model", "gpu-model-synthetic", "operator-approved-endpoint"))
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
