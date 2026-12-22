# Correct-answer recovery observations

## Defect and extracted implementation

Main `a6f175441ddb88dfa6e347464268d6a886499188` accepts any completed baseline response and labels the first completed post-outage response as recovered, even when exact match is false. Its generic timeout handler also loses whether an inference request was in progress at the observer deadline.

This focused change copies `platform_local/recovery.py` unchanged from draft PR #19 at `1777c664f6f3a793294f0334b1aef238f66d8d84` (blob `28f5fbd290ebc0f4ae8f478ded9b2a86fb41530c`). It extracts the four observer correctness methods and eight observer deadline methods from that draft's test files; draft-only production-review imports/classes are excluded. Those downstream review changes are not included.

## Required observation sequence

1. Gateway health and readiness return 200.
2. The existing known-answer English fixture completes with exact-match boolean true. Otherwise status remains baseline_failed and no stop/restore instruction or baseline-completed checkpoint is emitted.
3. Readiness returns 503 while gateway health remains 200. Gateway downtime alone does not establish an upstream outage.
4. After readiness returns 200, the known-answer request must complete with exact-match boolean true. Wrong completed answers and failed probes retain their outcomes but do not establish recovery; observation continues within its original deadline.

The existing `post_outage_inference_completed` checkpoint and `observed_unready_to_success_seconds` now refer to correct post-outage inference. Report fields record probe language, baseline outcome/exactness, recovery attempt/outcome counts and inexact completions. No answer text is retained by these fields.

## Deadline and cancellation records

The observer uses the same overall timeout and poll interval. `deadline_exceeded` identifies expiration of its own timeout. If a baseline or recovery probe is awaiting a response at expiration, its outcome is observer_deadline and exactness is null; a pending recovery probe is included in both attempt and outcome counts. A health/readiness wait or poll sleep does not invent an inference attempt.

Unrelated TimeoutError exceptions propagate instead of being mistaken for observer expiration. External cancellation also propagates. This is cooperative async cancellation, not a hard process, thread, OS or full-service deadline guarantee. Recovery CLI exit remains nonzero unless status is recovered; no automatic restart or deployment is introduced.

## Reproduction and limits

With the repository's pinned dependencies:

```sh
python -m unittest discover -s tests -p 'test_recovery*.py' -v
python -m unittest discover -s tests -v
```

Twelve extracted methods use synthetic HTTPX MockTransport answers, deliberate readiness transitions and cancellable waits. The four existing recovery tests remain unchanged. Expected full suite: 137 methods (125 main + 12). Actual counts, durations and skips must come from source-bound CI; no unavailable workstation or GPU execution is claimed.

This remains a single English known-answer observation, not bilingual quality acceptance, identity attestation, cause attribution or an automatic replay of the full quality set. Exactness is the existing benchmark sample's strip-and-compare rule; prompts and scoring are unchanged. Historical reports without a verified correct baseline cannot be retroactively accepted using this code.

Correct post-outage inference after an observed readiness failure is distinct from proving a model process restarted, gateway failover, database restoration and full-service recovery. No fresh GPU process restart, model reload, RTO/RPO, latency percentile, throughput, GPU-memory or cost measurement is provided. Independent bilingual label review/final evaluation, authorized NAWA access and private-staging acceptance remain pending. The separate #19 ConnectTimeout remains unresolved.
