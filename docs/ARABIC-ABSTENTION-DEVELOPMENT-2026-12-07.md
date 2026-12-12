# Arabic abstention development follow-up — 7 December 2026

## Result and boundary

A separate development-only prompt, `bilingual-conflict-v2-dev`, recovered the known unsafe Arabic abstention regression on the exposed old holdout. Arabic accuracy rose from 10/12 to 11/12; both challenge languages stayed 9/9. No baseline-correct case was lost across the three exposed datasets. All 120 paired real-model requests completed.

The original `bilingual-fewshot-v1` candidate, policy, review status and fresh corpus are byte-identical to the previous portfolio snapshot. This development result does not replace the frozen release candidate or approve promotion. The fresh held-out run remains pending at the owner's request. If the successor is selected later, establish a separate candidate freeze and independently reviewed untouched evaluation cycle; do not repoint the existing v1-bound corpus.

## Hypothesis and change

Frozen v1 showed an Arabic agreement example but only an English unresolved-conflict example. On `holdout-uncertainty-02-ar`, equally authoritative final records give different fees and neither supersedes the other. v1 incorrectly returned the first fee, 260, rather than UNKNOWN. Uneven example coverage may contribute; this experiment does not establish a causal explanation of the model's reasoning.

The successor adds an Arabic conflicting-evidence example with unrelated values (31 and 46), plus explicit value comparison and a warning against choosing the first value. Only the abstention prefix changes. Extraction and citation prefixes remain identical. These are exposed development cases, so this is a targeted regression repair, not independent generalisation evidence. The original unsuccessful procurement prompt experiment remains archived.

## Paired real-model results

| Exposed dataset | Frozen v1 EN → development v2 EN | Frozen v1 AR → development v2 AR |
| --- | --- | --- |
| bilingual-v1 | 9/9 → 9/9 | 9/9 → 9/9 |
| bilingual-holdout-v1 | 12/12 → 12/12 | 10/12 → 11/12 |
| bilingual-workstation-challenge-v1 | 9/9 → 9/9 | 9/9 → 9/9 |

Recovered case: `holdout-uncertainty-02-ar`, observed UNKNOWN. Remaining case: `holdout-number-02-ar`, expected 184 but observed 230. That extraction error is outside this abstention-only change. Both candidates retained all previously correct supported-answer controls; no new false abstentions were observed on these sets. The machine comparison separates unresolved cases, unsafe non-abstentions, false abstentions, recoveries and regressions by language.

## Reproducibility

Measured clean revision: `7c7f2473984169d54a7275384f299aeef9f3158c`; source remained unchanged. Same cached Qwen2.5-3B-Instruct-AWQ weights/tokenizer revision 3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd, AWQ/float16, RTX 3080 10 GiB, driver 610.88, local vLLM runtime, temperature 0, top-p 1, seed 0, output cap 16, context 1024, eager mode, one active sequence and GPU memory fraction 0.55. Exact model file hashes, prompt hashes, dataset hashes, synthetic outputs and generation accounting are in the raw experiment. All finish reasons were stop. Maximum observed prompt tokens: 497.

The runner started and stopped only its own offline loopback model process and used an in-process gateway adapter. It did not touch the existing dashboard, deploy externally, change credentials, promote a model or create infrastructure. The runtime emitted its previously observed semaphore-cleanup warning at shutdown. No new load, latency, recovery or cost experiment was performed; previous serving/recovery evidence applies to frozen v1, not this successor.

```bash
python -m rehearsal.workstation_runner   --vllm-executable /path/to/vllm-environment/bin/vllm   --model-dir /path/to/cached/3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd   --work-dir ../conflict-v2-runtime --output ../conflict-v2-experiment.json   --variants bilingual-fewshot-v1 bilingual-conflict-v2-dev   --datasets bilingual-v1 bilingual-holdout-v1 bilingual-workstation-challenge-v1
```

## Release controls and limitations

Tests verify the original freeze still validates, extraction/citation prompts are unchanged, pending review still blocks inference, and perfect development-successor results cannot substitute for the frozen candidate in the release decision. All original thresholds remain intact.

Synthetic templates, small samples and evaluator-provided task categories remain limitations. No independent review, OCR/layout, retrieval or live-application validation is added here. Local software verification is recorded separately. No external CI was triggered. Private staging and enterprise acceptance remain open.

- [Raw real-model experiment](../evidence/quality-conflict-v2-experiment.json)
- [Per-language comparison and invariant hashes](../evidence/quality-conflict-v2-comparison.json)
- [Development objective](../evidence/quality-conflict-v2-plan.json)
- [Software verification](../evidence/quality-conflict-v2-verification.json)
- [Original release decision](../evidence/quality-release-decision.json)

## Local software checks

Tested source `07d85e5fb0aca15f0855ed6ac4a286adc08a97dc`: 154 tests run, 153 passed and one PostgreSQL integration test skipped because an isolated DSN is absent. Existing branch-coverage gate passed at 64%; lint, scoped type checks and dependency consistency passed. No coverage or quality threshold was changed. Final subsequent edits add documentation and verification evidence only. The original dashboard health check remained HTTP 200.
