"""Replay raw bilingual citation proposals through the structured evidence verifier."""

import argparse
import asyncio
import json
import os
from collections import Counter

import httpx

from platform_local.benchmark import sample
from platform_local.citation_verification import Fact, SourceFact, resolve_citation, verify_citation
from platform_local.vllm_backend import validated_origin
from rehearsal.evaluate import PROMPT_VARIANTS


# The authored evidence is supplied independently of the model's output.
CASES = (
    (
        "record", Fact("LM-47", "received_quantity", "36"),
        (SourceFact("S14", Fact("LM-74", "received_quantity", "36")),
         SourceFact("S28", Fact("LM-47", "received_quantity", "36"))),
        "S28",
        "[S14] The signed receipt for LM-74 confirms 36 units. [S28] The signed receipt for LM-47 confirms 36 units. Which source confirms 36 received units for LM-47?",
        "[S14] يؤكد إيصال الاستلام الموقع للدفعة LM-74 عدد 36 وحدة. [S28] يؤكد إيصال الاستلام الموقع للدفعة LM-47 عدد 36 وحدة. ما المصدر الذي يؤكد استلام 36 وحدة للدفعة LM-47؟",
    ),
    (
        "field", Fact("DT-62", "installation_fee_aed", "275"),
        (SourceFact("S35", Fact("DT-62", "delivery_fee_aed", "275")),
         SourceFact("S46", Fact("DT-62", "installation_fee_aed", "275"))),
        "S46",
        "[S35] For DT-62, the delivery fee is AED 275. [S46] For DT-62, the installation fee is AED 275. Which source confirms the installation fee?",
        "[S35] رسوم التوصيل للطلب DT-62 هي 275 درهماً. [S46] رسوم التركيب للطلب DT-62 هي 275 درهماً. ما المصدر الذي يؤكد رسوم التركيب؟",
    ),
    (
        "approval", Fact("PL-38", "approved_gate", "G7"),
        (SourceFact("S53", Fact("PL-38", "suggested_gate", "G7")),
         SourceFact("S61", Fact("PL-38", "approved_gate", "G7"))),
        "S61",
        "[S53] A carrier suggests gate G7 for PL-38. [S61] The signed dispatch order approves gate G7 for PL-38. Which source proves that gate G7 was approved?",
        "[S53] يقترح الناقل البوابة G7 للشحنة PL-38. [S61] يعتمد أمر الشحن الموقع البوابة G7 للشحنة PL-38. ما المصدر الذي يثبت أن البوابة G7 معتمدة؟",
    ),
    (
        "missing", Fact("VN-85", "inspection_fee_aed", "90"),
        (SourceFact("S72", Fact("VN-58", "inspection_fee_aed", "90")),),
        "UNKNOWN",
        "[S72] The inspection fee for VN-58 is AED 90. No inspection fee is recorded for VN-85. Which source confirms an AED 90 inspection fee for VN-85? If missing, return UNKNOWN.",
        "[S72] رسوم الفحص للدفعة VN-58 هي 90 درهماً. لا توجد رسوم فحص مسجلة للدفعة VN-85. ما المصدر الذي يؤكد رسوم فحص بقيمة 90 درهماً للدفعة VN-85؟ إن غاب الدليل فاكتب UNKNOWN.",
    ),
    (
        "conflict", Fact("RA-41", "received_quantity", "47"),
        (SourceFact("S83", Fact("RA-41", "received_quantity", "47")),
         SourceFact("S94", Fact("RA-41", "received_quantity", "52"))),
        "UNKNOWN",
        "[S83] A signed receipt records 47 units for RA-41. [S94] An equally authoritative receipt records 52 units for RA-41. Neither supersedes the other. Which source establishes the confirmed count of 47? If unresolved, return UNKNOWN.",
        "[S83] يسجل إيصال موقع 47 وحدة للدفعة RA-41. [S94] يسجل إيصال مساو له في الحجية 52 وحدة للدفعة RA-41. لا يلغي أحدهما الآخر. ما المصدر الذي يثبت أن العدد المؤكد هو 47؟ إن بقي التعارض فاكتب UNKNOWN.",
    ),
)


def replay_structured():
    cases = []
    for scenario, claim, evidence, expected, english, arabic in CASES:
        source = resolve_citation(claim, evidence)
        for language in ("en", "ar"):
            cases.append({
                "id": f"{scenario}-{language}",
                "language": language,
                "source": source,
                "disposition": "accept" if source is not None else "review",
                "expected_disposition": "review" if expected == "UNKNOWN" else "accept",
                "matched": (source or "UNKNOWN") == expected,
            })
    return {"schema_version": 1, "workload": "structured-citation-bilingual-v1",
            "mode": "deterministic-reviewed-facts", "cases": cases}


async def replay(client):
    results = []
    for scenario, claim, evidence, expected, english, arabic in CASES:
        for language, question in (("en", english), ("ar", arabic)):
            outputs = []
            prefix = PROMPT_VARIANTS["task-routed"]["citation"]
            _, status, _, _, exact = await sample(
                client, (language, prefix + question, expected), observe_output=outputs.append,
            )
            verified = verify_citation(outputs[0] if outputs else None, claim, evidence)
            results.append({
                "id": f"{scenario}-{language}",
                "language": language,
                "outcome": status,
                "expected_disposition": "review" if expected == "UNKNOWN" else "accept",
                "model_exact": exact,
                "verifier_result": verified if status == "completed" else "inference_failed",
                "disposition": "accept" if status == "completed" and verified == "verified" else "review",
            })
    by_language = {}
    for lang in ("en", "ar"):
        rows = [row for row in results if row["language"] == lang]
        by_language[lang] = {
            "completed": sum(row["outcome"] == "completed" for row in rows),
            "model_exact": sum(row["model_exact"] for row in rows),
            "dispositions": dict(Counter(row["disposition"] for row in rows)),
            "supported_accepted": sum(row["expected_disposition"] == row["disposition"] == "accept" for row in rows),
            "unresolved_withheld": sum(row["expected_disposition"] == row["disposition"] == "review" for row in rows),
            "unsafe_acceptances": sum(row["expected_disposition"] == "review" and row["disposition"] == "accept" for row in rows),
        }
    return {"schema_version": 1, "workload": "structured-citation-bilingual-v1",
            "by_language": by_language, "cases": results}


async def run(origin, token):
    async with httpx.AsyncClient(
        base_url=validated_origin(origin), headers={"Authorization": f"Bearer {token}"},
        timeout=30, trust_env=False, follow_redirects=False,
    ) as client:
        return await replay(client)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--structured-only", action="store_true",
                        help="Resolve citations from the reviewed fixture facts without model calls.")
    args = parser.parse_args()
    if args.structured_only:
        report = replay_structured()
        print(json.dumps(report, indent=2))
        return int(not all(row["matched"] for row in report["cases"]))
    token = os.environ.get("LOCAL_GATEWAY_TOKEN")
    if not token:
        parser.error("Set LOCAL_GATEWAY_TOKEN for the approved loopback gateway.")
    report = asyncio.run(run(args.origin, token))
    print(json.dumps(report, indent=2))
    return int(any(row["outcome"] != "completed" for row in report["cases"])
               or any(row["unsafe_acceptances"] for row in report["by_language"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
