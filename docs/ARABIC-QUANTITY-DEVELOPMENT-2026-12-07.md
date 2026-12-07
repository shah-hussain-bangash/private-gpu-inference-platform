# Arabic quantity-field development — 7 December 2026

## Result and acceptance boundary

Development-only `bilingual-fields-v4-dev` recovered the remaining known Arabic extraction miss without losing any baseline-correct exposed case. Its previous development baseline is `bilingual-conflict-v2-dev`, which already contains the Arabic abstention fix. The latest variant scored 60/60 across the three exposed datasets, 30 cases per language in total. These cases were used for prompt development; this is not independent held-out evidence.

The frozen release candidate remains `bilingual-fewshot-v1`. Its prompt, original quality policy, fresh corpus and pending review file are byte-identical to the preceding snapshot. Neither development successor is eligible under that existing release contract. Fresh held-out evaluation remains pending at the owner's request. A selected successor needs a separate candidate freeze and independently reviewed untouched evaluation cycle; do not retarget the original v1-bound corpus.

## Error and experiments

`holdout-number-02-ar` asks for the supplier-confirmed quantity. The model selected the reserved quantity 230 instead of the confirmed 184. The first experiment adds bilingual examples distinguishing requested/reserved/confirmed fields with unrelated values. It changes only the extraction prefix; citation and corrected abstention remain identical.

That first experiment, `bilingual-fields-v3-dev`, recovered the target but regressed `fresh-quantity-ar`: expected accepted quantity 236, observed quarantined quantity 74. Both values belong to the same record. It therefore **failed** the unchanged no-regression development objective, despite still reaching the numerical 8/9 Arabic challenge floor. No threshold was lowered, and the raw failed experiment is retained.

The second experiment adds a contrasting accepted-versus-quarantined example using unrelated values 42 and 17. It retains the supplier-confirmation example and all earlier prompts. The quantity request can refer to different positions in the text, so these examples illustrate field selection rather than a first/last-number shortcut. This is a development hypothesis, not a causal explanation of model reasoning.

## Paired real-model results

Each cell shows English / Arabic. Dataset sample sizes per language are 9, 12 and 9. All comparisons use the same exposed synthetic inputs.

| Dataset | Baseline conflict-v2 | Failed fields-v3 | Fields-v4 development |
| --- | --- | --- | --- |
| Development | 9/9 / 9/9 | 9/9 / 9/9 | 9/9 / 9/9 |
| Old holdout, exposed | 12/12 / 11/12 | 12/12 / 12/12 | 12/12 / 12/12 |
| Challenge, exposed | 9/9 / 9/9 | 9/9 / 8/9 | 9/9 / 9/9 |

The v4 comparison completed 120/120 requests (60 baseline plus 60 successor). The earlier v3 comparison separately completed 120/120. Baseline was re-run in each owned runtime. These 240 requests reuse the same 60 unique exposed cases and do not create 240 independent quality samples. The v4 candidate itself completed 60/60 correct outputs with no regressions on this exposed set.

V4 recovered `holdout-number-02-ar` to exactly 184, kept `fresh-quantity-ar` at 236 and retained corrected `holdout-uncertainty-02-ar` at UNKNOWN. All candidate citation and abstention cases stayed correct. V3 traded one recovery for one regression; v4 recovered one case with none lost.

## Reproducibility

V3 measurement revision: `63d10209bd98508d24d3e5069e4c4af70db331c4`.

V4 measurement revision: `0a9591cb2a7b754c6efbc0004fdb437689d05d41`.

Both reports confirm unchanged source. Same cached Qwen2.5-3B-Instruct-AWQ weights/tokenizer revision 3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd, AWQ/float16, RTX 3080 10 GiB, driver 610.88, temperature 0, top-p 1, seed 0, output cap 16, context 1024, eager mode, one active sequence and GPU memory fraction 0.55. The reports contain exact file/prompt/dataset hashes and per-case generation accounting. All finish reasons were stop; maximum prompt lengths were 531 (v3 comparison) and 658 (v4 comparison), within the fixed context including the reserved output budget.

Runtimes were offline, loopback-only and separately owned. Only their own model process groups were started/stopped; the existing dashboard was preserved. Runtime shutdown emitted the previously recorded semaphore-cleanup warning. No external deployment, credential change, merge or resource provisioning occurred. No new load, latency, recovery or cost measurement was performed for these variants; older serving evidence applies to its original candidate and revision.

```bash
python -m rehearsal.workstation_runner \
  --vllm-executable /path/to/vllm-environment/bin/vllm \
  --model-dir /path/to/cached/3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd \
  --work-dir ../fields-v4-runtime --output ../fields-v4-experiment.json \
  --variants bilingual-conflict-v2-dev bilingual-fields-v4-dev \
  --datasets bilingual-v1 bilingual-holdout-v1 bilingual-workstation-challenge-v1
```

To reproduce the failed experiment, substitute `bilingual-fields-v3-dev` and use different output/cache paths. Do not tune against the fresh held-out set.

## Gates, software and limits

| Check | Result |
| --- | --- |
| V3 exposed recovery with zero regressions | Fail: new accepted/quarantined error |
| V4 exposed recovery with zero regressions | Pass, development scope only |
| Request completion / source unchanged | Pass in both comparisons |
| Frozen candidate/policy/corpus/review unchanged | Pass, exact bytes checked |
| Fresh independent labels and final run | Pending |
| Existing overall release decision | Block |
| Production and enterprise acceptance | Not established |

Tests verify citation/abstention isolation for both successors, the frozen v1 contract, and rejection of perfect successor fixture reports as substitutes for the frozen release candidate. Software checks are recorded separately below. No external CI was triggered.

Small synthetic samples, repeated templates, exposed prompt tuning and evaluator-provided task categories remain limitations. There is no new independent reviewer, OCR/layout, retrieval, real-application or sustained-serving evidence. Do not interpret 60/60 exposed matches as production accuracy.

- [V3 raw failed experiment](../evidence/quality-fields-v3-experiment.json)
- [V4 raw experiment](../evidence/quality-fields-v4-experiment.json)
- [Case-level comparisons and invariant hashes](../evidence/quality-fields-development-comparison.json)
- [V3 objective](../evidence/quality-fields-v3-plan.json) / [V4 objective](../evidence/quality-fields-v4-plan.json)
- [Software verification](../evidence/quality-fields-development-verification.json)
- [Original blocked release decision](../evidence/quality-release-decision.json)

## Local software verification

Source `05e341d764568c6fdaa12b281008bf32e68131bf`: 155 tests run, 154 passed, one isolated PostgreSQL integration test skipped. Branch coverage was 65%, passing the unchanged 64% minimum. Lint, scoped typing and dependency checks passed. No quality or coverage threshold changed. Subsequent final edits add documentation and verification evidence only.
