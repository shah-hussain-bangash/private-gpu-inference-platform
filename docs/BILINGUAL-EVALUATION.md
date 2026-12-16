# Bilingual model evaluation

Current local update: [7 December quality, release and recovery evidence](QUALITY-EXPERIMENT-2026-12-07.md). Fresh held-out review/run and private staging remain pending. Historical results below retain their original revisions and scope.

The [frozen synthetic procurement corpus](../evaluation/bilingual-v1.json) contains **18 cases**, with nine matched English–Arabic pairs. The three categories test extracting a specific field, identifying the source that supports a claim, and returning `UNKNOWN` for missing or conflicting evidence. These are small, auditable scenarios. The sample does not establish performance on scanned documents, open-ended answers or a production workload.

## Score reviewed quotation citations offline

Keep the approved, de-identified manifest in the document owner's workspace. Each case contains a canonical claim, the structured facts produced from its authorized evidence, and an independently reviewed expected source ID. Assign the expected source before running the resolver. Use `null` when the case should go to human review. Label English, Arabic and mixed-language cases as `en`, `ar` and `mixed`.

This example is synthetic.

```json
{
  "schema_version": 1,
  "cases": [{
    "language": "ar",
    "claim": {"record_id": "R-10", "field": "received_quantity", "value": "36"},
    "evidence": [{
      "source_id": "S12",
      "fact": {"record_id": "R-10", "field": "received_quantity", "value": "36"}
    }],
    "expected_source": "S12"
  }]
}
```

```bash
python -m rehearsal.reviewed_citation_evaluation /approved/citation-manifest.json \
  > /approved/citation-aggregate.json
```

The scorer makes no network calls. It emits aggregate counts overall and by language for correct citations, wrong citations, supported claims withheld, and unresolved claims sent to review or accepted. Exit status 1 flags a wrong citation or an unresolved claim that was accepted. Exit status 2 indicates an invalid manifest. A successful run can still withhold supported claims. Record extraction quality separately, since this scorer operates on structured facts.

## Run against an approved gateway

Start the gateway as described in the [GPU rehearsal](GPU-REHEARSAL.md). Set the usual application token. Supply the tested Git revision and document the serving image, model and runtime with the benchmark evidence. The environment label is an operator declaration.

```bash
RESULT_PATH="$(mktemp)"
python3 -m rehearsal.evaluate --label private-model-baseline --revision "$(git rev-parse HEAD)" \
  --environment operator-approved-endpoint --min-exact-match "$AGREED_MINIMUM" > "$RESULT_PATH"
```

Agree the exact-match threshold before running the comparison. Use a decimal from 0 to 1. Omit the threshold to collect measurements without a passing grade. Use `--origin` for an approved gateway other than the default loopback address. Reports record the corpus SHA-256, revision, per-language and per-category counts, and each case's outcome. They exclude prompts and generated text.

Scoring strips surrounding whitespace and otherwise requires the instructed exact output. A quality gate passes only when **each language** meets the threshold and **all requests complete**. Failures remain in the denominator. For nine cases per language, one mismatch gives 8/9, about 88.9%. Run the same pinned corpus, output settings and threshold on both approved endpoints when comparing hosting options. Pass the matching session's `--capture-id` to link the quality report for the [hosting comparison](HOSTING-COMPARISON.md).

## Verified fixture evidence

All 36 local tests passed. In a separate loopback HTTP test, the protocol fixture returned one deliberate Arabic citation error. All requests completed, English matched 9/9 and Arabic matched 8/9, and the 1.0 test threshold rejected the run. That exercise validates the evaluator's behavior. The CPU real-model results below use measurement-only mode. An application-owner-approved threshold is pending.

## Real-model CPU baseline

A small Qwen2.5-0.5B-Instruct Q4_K_M model ran in llama.cpp on a GitHub-hosted CPU runner with two threads and a 2,048-token context. Requests passed through this project's gateway. The model file matched its published SHA-256 and the runner recorded the serving image digest. See the [hosted CPU run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46924206266) and [retained evaluation report](../evidence/cpu-model-evaluation-46924206266.json).

| Language | Completed | Exact match |
| --- | ---: | ---: |
| English | 9/9 | 4/9 |
| Arabic | 9/9 | 0/9 |

Every HTTP request completed. This small model/configuration achieved **4/18 exact matches** on the frozen synthetic corpus. The run did not apply an approved quality threshold. It captures match outcomes and does not retain generated text, so the report cannot distinguish formatting from factual errors. Results apply to this model, settings and corpus. GPU inference and the planned 7B model remain untested.

## Why the CPU model missed the Arabic cases

The [diagnostic rerun](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46925313374) used the same model checksum, runtime image digest, corpus, two CPU threads, context size and 16-token response budget as the baseline. It reproduced **4/9 English and 0/9 Arabic** exact matches. The [verified synthetic-output trace](../evidence/cpu-model-diagnostics-46925313374.json) retains generated answers for this run alone.

- **The prescribed format was often missing.** The model gave 12 days in a full English explanation for the Arabic delivery prompt. It also embedded the correct English supplier code in a sentence. Both fail the strict output contract even though the expected value appears.
- **Some answers introduced unsupported content.** For the Arabic subtotal case, the model returned the number 850 but called it British pounds. The English conflict case selected five days instead of returning `UNKNOWN`.
- **Some answers ended without a usable value.** Several Arabic outputs stopped in introductory prose or partway through a code. The trace does not capture upstream finish reasons, so it cannot establish why each output stopped.

The optional diagnostic removes a narrow set of answer labels and quote wrappers and converts decimal digits for numeric-only answers. **Zero misses in this run qualified as recognized format variants.** This conservative diagnostic neither changes exact-match scoring nor attempts to infer semantic equivalence. Enable tracing with `--trace-synthetic-output` only in synthetic CPU or protocol-fixture mode. The default reports omit outputs, and the operator-approved endpoint mode rejects tracing.

The [full CPU regression workflow](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46925313235) passed after this change. This run characterizes the small CPU model and its output settings. Any change to the model, prompt, or token budget needs a separately labelled comparison.

## Controlled comparison of 16 and 64 output tokens

The [paired CPU workflow](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46926216973) ran both budgets through the same gateway and llama.cpp server. The [paired reports](../evidence/cpu-token-budget-46926216973.json) preserve the synthetic outputs and the verified artifact checksum. Both runs used the same revision, corpus checksum, model file, runtime image, CPU settings, and strict scoring.

| Maximum output tokens | English exact match | Arabic exact match | Completed requests |
| ---: | ---: | ---: | ---: |
| 16 | 4/9 | 0/9 | 18/18 |
| 64 | 4/9 | 0/9 | 18/18 |

Twelve outputs changed. Zero cases changed exact-match outcome. For example, the higher limit let the model complete supplier code `P-13` within an Arabic sentence. The task required the code alone. Another answer continued to use an unsupported currency after extending its explanation. The higher budget gave some answers more room to complete their text and made no improvement in strict accuracy on this corpus. Both runs were measurement only. GPU serving and the planned 7B model remain untested.

## Constrained decoding at 64 output tokens

The [paired CPU workflow](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46927730026) sent the same 18 prompts through the gateway to one pinned llama.cpp server. The second pass added a fixed [answer grammar](../rehearsal/cpu_gateway.py) for all cases. The grammar permits an ASCII integer, a supplier code, a source ID, or `UNKNOWN`. It does not receive case IDs, category labels, or expected answers. Prompts, token budget, model, and strict scoring stayed fixed. The [paired reports](../evidence/cpu-constrained-output-46927730026.json) preserve the synthetic outputs, grammar checksum and verified artifact checksum.

| Decoding | English exact match | Arabic exact match | Format valid | Completed |
| --- | ---: | ---: | ---: | ---: |
| Unconstrained | 4/9 | 0/9 | 5/18 | 18/18 |
| Grammar constrained | 5/9 | 1/9 | 18/18 | 18/18 |

The grammar recovered the English supplier-code case and one Arabic abstention case. It still produced wrong answers in 12 cases. The Arabic subtotal, for example, came back as `185000` when the supported value was `850`. The format validator checked the shape of the trimmed response separately from exact-match scoring.

This was one paired run on a small synthetic corpus. The unconstrained pass reproduced the exact-match outcomes of the earlier 64-token run, with different response text in 10 cases. The observed gain needs replication on a held-out set before it informs a release decision. GPU serving, real procurement inputs, and an application-owner-approved threshold remain pending.

## Replication on 24 held-out cases

The [held-out corpus](../evaluation/bilingual-holdout-v1.json) adds 12 English–Arabic pairs written after the original grammar experiment. Each language has four extraction, four citation, and four abstention cases. The abstention category includes two cases that require `UNKNOWN` and two that require a supported value. The original corpus remains the evaluator default. Pass `--dataset bilingual-holdout-v1` to select the new set. The hosted CPU workflow defaults to the holdout and lets operators select either set when dispatching it manually.

The [held-out CPU run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46928478901) reused the pinned model, serving image, grammar, 64-token budget, and exact-match scoring. The [paired reports](../evidence/cpu-bilingual-holdout-46928478901.json) include all case outcomes and the verified artifact checksum.

| Decoding | English exact match | Arabic exact match | Format valid | Completed |
| --- | ---: | ---: | ---: | ---: |
| Unconstrained | 3/12 | 1/12 | 7/24 | 24/24 |
| Grammar constrained | 5/12 | 2/12 | 24/24 | 24/24 |

The constraint recovered two English supplier-code answers and the Arabic inventory count `57`. The Arabic extraction and citation categories each scored 0/4 even with the grammar. For example, the model returned `1840` for a confirmed quantity of `184`. Both synthetic corpora showed higher format compliance and a small gain in exact answers. Seventeen held-out answers remained wrong with constrained decoding. This measurement supports keeping the format check separate from the bilingual release gate. Application-owner thresholds, real workflows, and GPU performance remain unverified.

## Comparing 0.5B and 1.5B models on CPU

The [1.5B hosted run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46929358288) tested the same 24 held-out cases as the [verified 0.5B baseline](../evidence/cpu-bilingual-holdout-46928478901.json). Both used official Qwen2.5-Instruct Q4_K_M GGUF weights, the same pinned llama.cpp image, two CPU threads, a 2,048-token context, the same 64-token response limit, and the same scoring. The grammar digest matched across both constrained runs. The [1.5B reports](../evidence/cpu-model-size-46929358288.json) retain all case outcomes and the verified archive checksum.

| Model | Decoding | English exact match | Arabic exact match | Valid format |
| --- | --- | ---: | ---: | ---: |
| Qwen2.5 0.5B | Unconstrained | 3/12 | 1/12 | 7/24 |
| Qwen2.5 0.5B | Grammar constrained | 5/12 | 2/12 | 24/24 |
| Qwen2.5 1.5B | Unconstrained | 5/12 | 3/12 | 11/24 |
| Qwen2.5 1.5B | Grammar constrained | 8/12 | 7/12 | 24/24 |

All 24 requests completed per profile. With the grammar, the larger model improved Arabic extraction from 0/4 to 2/4 and citation from 0/4 to 3/4. It still returned the reserved quantity of `230` in both languages when the confirmed amount was `184`. Nine answers were incorrect even under the strongest configuration tested here.

The evaluation used the retained 0.5B baseline from its earlier successful run. The repeated 0.5B job encountered a transient image registry error and its retry was queued when these results were recorded. The runs measure synthetic task accuracy. They do not establish statistically robust quality, production readiness, or GPU latency and capacity.

## Release decision from recorded evidence

`python -m rehearsal.release_gate` consumes a standalone evaluator report. Supply the expected dataset, tested Git revision, environment, token budget, and separate English and Arabic thresholds. The command checks the frozen case inventory, recomputes completion and exact-match totals, and blocks if any request is incomplete or either language misses its threshold. The output includes the input report checksum and uses exit code 0 for allow, 1 for block, and 2 for invalid evidence.

The hosted CPU rehearsal replays the recorded 1.5B constrained result with an illustrative 60% minimum per language. English meets it at 8/12 and Arabic falls short at 7/12, so the command exits with code 1. The workflow expects that rejection and retains the decision as an artifact. See the [hosted replay](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46930754049) and the [verified decision record](../evidence/bilingual-release-decision-46930754049.json). These thresholds demonstrate the release workflow. A deployment owner must supply approved thresholds and evidence collected for the exact candidate. The command reads local evidence and makes no deployment changes. Its checksum identifies the input bytes. Keep the evaluator and its artifacts in a trusted release pipeline.

Use `--minimum-extraction`, `--minimum-citation`, or `--minimum-abstention` to require a task-specific exact-match rate in each language. The gate calculates task totals from the frozen case outcomes. If a report includes task summaries, they must agree with those totals. The decision shows task results for both languages and uses a null threshold for any task without a configured minimum.

The current CPU rehearsal uses an illustrative 55% overall minimum and a 60% extraction minimum. The retained 1.5B run clears the overall minimum in both languages, but Arabic extraction scores 2/4, so the task gate blocks it. Agree the task minimums with the application owner before evaluating a staging candidate.

## Workstation evidence consistency

The [held-out dataset identity guard](FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) requires review for byte-identical copies as well as the canonical corpus path. Changed bytes retaining that dataset identity fail before requests; the review digest must match the loaded bytes. Synthetic alias tests add no fresh quality results or label approval.

The [offline consistency checks](QUALITY-EVIDENCE-INTEGRITY.md) re-score retained synthetic answers and reject duplicate dataset/prompt runs. This prevents contradictory flags or silently overwritten failures from becoming local quality evidence. Original measurements and frozen review/policy remain unchanged. This does not authenticate reports or integrate the workstation policy into deployment enforcement.

## Paired bilingual error diagnostic

The [offline exposed-error analysis](BILINGUAL-ERROR-ANALYSIS.md) separates required abstentions from answerable controls and records per-language recoveries/regressions. It reproduces the old Arabic 10/12 total hiding a citation recovery and a required-abstention regression. Strict trace validation is shared with the existing quality comparison; no thresholds or release authorization change. Fresh held-out analysis is unsupported.

[Evaluation sampler validation](SAMPLER-EVIDENCE-INTEGRITY.md) rejects ambiguous JSON and malformed response frames, preserving failed-request denominators in synthetic quality/load checks. Historical scores remain source-bound; no new model or held-out acceptance is claimed.
