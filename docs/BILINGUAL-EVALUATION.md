# Bilingual model evaluation

The [frozen synthetic procurement corpus](../evaluation/bilingual-v1.json) contains **18 cases**, with nine matched English–Arabic pairs. The three categories test extracting a specific field, identifying the source that supports a claim, and returning `UNKNOWN` for missing or conflicting evidence. These are small, auditable scenarios. The sample does not establish performance on scanned documents, open-ended answers or a production workload.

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

All 36 local tests passed. In a separate loopback HTTP test, the protocol fixture returned one deliberate Arabic citation error. All requests completed, English matched 9/9 and Arabic matched 8/9, and the 1.0 test threshold rejected the run. That exercise validates the evaluator's behavior. Real model results and an application-owner-approved threshold are pending.

## Real-model CPU baseline

A small Qwen2.5-0.5B-Instruct Q4_K_M model ran in llama.cpp on a GitHub-hosted CPU runner with two threads and a 2,048-token context. Requests passed through this project's gateway. The model file matched its published SHA-256 and the runner recorded the serving image digest. See the [hosted CPU run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46924206266) and [retained evaluation report](../evidence/cpu-model-evaluation-46924206266.json).

| Language | Completed | Exact match |
| --- | ---: | ---: |
| English | 9/9 | 4/9 |
| Arabic | 9/9 | 0/9 |

Every HTTP request completed. This small model/configuration achieved **4/18 exact matches** on the frozen synthetic corpus. The run did not apply an approved quality threshold. It captures match outcomes and does not retain generated text, so the report cannot distinguish formatting from factual errors. Results apply to this model, settings and corpus. GPU inference and the planned 7B model remain untested.
