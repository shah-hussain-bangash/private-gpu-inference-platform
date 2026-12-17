# Load-probe correctness and comparable hosting evidence

The comparison/readiness tools previously treated completed load requests as sufficient, ignoring the benchmark's recorded per-language exact-answer results. A run could therefore meet declared quality, latency and throughput thresholds while returning wrong known probe answers under load. Private/managed comparisons also did not bind the load language mix.

Each standard profile must now include `exact_match.en` and `exact_match.ar` with integer `attempted`/`matched` counts. Counts must be nonnegative and ordered; attempted totals must equal requested totals, and exact matches cannot exceed completed outcomes. Request/concurrency and outcome counts must be coherent integers, not booleans/floats. Missing/corrupt evidence raises an invalid-input error; a coherent wrong/incomplete run remains valid evidence of a failed load.

The summary distinguishes `load_completed` from `load_outputs_correct`. Technical eligibility and advisory capacity require both. Private and managed profiles must also match per-language attempted counts, alongside the existing code/workload/concurrency/warmup/corpus/budget criteria. Cost normalization is withheld unless both endpoints are technically eligible; this avoids a cost comparison based on wrong, incomplete or otherwise ineligible traffic. Capacity details label the existing rate as completed requests/s rather than implying that wrong answers were successful.

The direct comparison CLI now uses the existing strict JSON decoder, rejecting duplicate keys and nonfinite values before interpreting counts. Invalid CLI inputs return exit 2 with a generic diagnostic. Existing standard `platform_local.benchmark` captures already emit the answer-count fields. Older/custom reports lacking them require actual recorded evidence; do not backfill historical results with assumed successes. The custom December 11 workstation report is a different format and remains unchanged, not silently converted or recertified.

## Synthetic regression and source replay

All inputs here are authored fixtures, including device metadata and declared costs. They are not model outputs, hardware measurements or actual spend. Ten new methods cover wrong baseline/concurrent private answers, wrong managed answers, valid positives, missing/invalid counters, language-mix mismatch, outcome reconciliation, coherent failures, advisory capacity and missing/duplicate CLI input.

The same corrected fixtures replayed against exact parent modules at `37c85ede9f2cddac53f7432bac7ffbfd2262a15c` did not pass all ten methods: 17 assertion failures and three errors across subcases in 0.011 seconds. Expected new fields are absent in the old implementation. The first draft of the test used `private` instead of the existing `private_gpu` result key; that setup error was fixed before this source-pinned parent replay. The fixed expanded selection passed **50 tests in 0.881 seconds, no skips**, Windows Python 3.14.8.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_load_correctness_evidence test_hosting_comparison test_production_readiness test_readiness_quality_criteria test_recovery_correctness test_recovery_deadlines
python evidence/load-correctness-parent-replay-2026-12-16.py
# Expected exit 1: pinned parent does not satisfy the new regression contract.
```

The parent replay checks Git/fixture SHA-256, loads two repository-owned parent modules only in its own fresh Python process, and runs the synthetic test suite. It makes no request, starts no model/cluster/service, changes no checkout or release state, and uses only owned temporary files. It requires the pinned parent commit locally. [Replay source](../evidence/load-correctness-parent-replay-2026-12-16.py) · [provenance/protected-input hashes](../evidence/load-correctness-provenance-2026-12-16.json) · [previous CI](../evidence/readiness-criteria-ci-49742419918.json). Existing test helpers gained authored positive counts; the simulated one-failure case was updated coherently. No measured artifact was edited.

## Limits and acceptance

These checks validate declared summary consistency and known functional probe answers, not raw per-request timing, attributable billing, complete generation/model equivalence or representative document quality under load. Latency/throughput remain caller-reported measurements; no new speed/cost advantage is established. A green synthetic suite is not capacity or production acceptance.

Current source, tested merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Lint/type tools are unavailable locally and remain required CI checks. [Staging/enterprise prerequisites](ACCEPTANCE-HANDOFF.md), independent review (0/30), paused final held-out inference and GPU startup are unchanged. Frozen prompts/datasets/thresholds, unsafe Arabic abstention, network timeouts and historical recovery limitations remain. No new model quality/load/recovery/GPU-memory/cost measurement occurred. Existing services, credentials, private settings, original database and shared state were preserved; nothing was deployed or merged.

The pinned parent replay requires its recorded publication checkout `71b3c604e2a26f311be6be56c9a7ef7a3dc2af85`; later fixture changes correctly trigger its source guard. Exit 1 alone is not reproduction proof: require the recorded test inventory/results and verified sources. New [performance consistency](LOAD-PERFORMANCE-CONSISTENCY.md) checks remain separate from that historical replay.

[Historical replay classification](REPLAY-OUTCOME-CLASSIFICATION.md) distinguishes reproduced baseline failures (exit 1 with the pinned test result) from invalid/stale setup (exit 2). The historical replay artifact is preserved; neither result authorizes release.
