# Performance-summary consistency

The hosting comparator previously trusted declared throughput without checking completed requests and elapsed time. It now requires positive finite `elapsed_seconds` for each baseline/concurrent profile and verifies rate/duration/count consistency before eligibility or advisory capacity can be compiled. Missing or contradictory input returns CLI exit 2; it is not treated as a measured performance failure.

Standard capture rounds elapsed seconds to four decimal places, throughput to three decimal places and latency milliseconds to three decimal places. The checker uses half-unit bounds (0.00005 seconds, 0.0005 requests/s, 0.0005 ms) and intersects the possible duration ranges implied by all fields. It avoids naively dividing by already-rounded elapsed time. Provided completed-request p95 latencies cannot exceed the possible profile duration, and first-delta p95 cannot exceed completion p95. Zero completions require zero rate and no completed-request latency. These are serialization-consistency bounds, not statistical confidence intervals. Existing latency/throughput targets are unchanged.

The report includes `load_performance_consistency` and the possible-duration intervals. Different coherent private/managed durations remain valid comparisons: equal workload does not require equal performance. Standard captures already emit elapsed time. Custom/older inputs without it need actual recorded evidence; do not invent or backfill historical measurements. Authored fixtures gained coherent durations/rates, not new actual measurements.

## Verification

Ten new synthetic methods: parent behavior had nine nonpassing methods and 17 failed subcases in 0.008 seconds. The fixed expanded selection passed **60 tests in 1.195 seconds**, Windows Python 3.14.8, no skips. Tests cover rate/count discrepancies in both profiles, missing/invalid duration, valid rounding, differing endpoint durations, zero completions, latency/order and joint-rounding contradictions, advisory rejection and CLI exit 2.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_load_performance_consistency test_load_correctness_evidence test_hosting_comparison test_production_readiness test_readiness_quality_criteria test_recovery_correctness test_recovery_deadlines
python -m rehearsal.documentation_links
```

[Provenance](../evidence/load-performance-provenance-2026-12-16.json) preserves 160 prior artifacts and protected quality inputs. [Previous CI](../evidence/load-correctness-ci-49745223393.json) belongs to `71b3c604e2a26f311be6be56c9a7ef7a3dc2af85`. Current source/merge and CI results are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Earlier source-pinned replay scripts require their recorded publication revision; changed fixtures are deliberately refused. The load-correctness parent replay therefore belongs to the 71b3c60 checkout, not arbitrary later tips.

This validates declared summary arithmetic, not authentic clocks, raw request timings, billing, representative model capacity or deployment identity. No model, GPU startup, held-out inference, service or external deployment was run locally. Frozen thresholds, labels/review (0/30), Arabic abstention regression, historical GPU/network failures and paused final run remain unchanged. No new real-model quality, latency, recovery, memory or cost result is claimed. [Staging dependencies](ACCEPTANCE-HANDOFF.md) remain open. Existing services/settings/credentials/shared state were preserved; nothing was merged or deployed.
