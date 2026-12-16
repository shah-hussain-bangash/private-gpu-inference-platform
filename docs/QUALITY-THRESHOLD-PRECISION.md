# Exact quality threshold decisions

The generic release checker and hosting comparison shared a decimal rounding weakness: 8/9 was incorrectly accepted against 0.88888888888888888888888888889. The required match product is actually 8.00000000000000000000000000001. A tiny positive floor could also underflow to zero and admit zero matches. These are reproduced synthetic arithmetic defects, not demonstrated bypasses of frozen model promotion.

At this milestone both callers used one exact product comparison in `rehearsal.release_gate`; the [follow-up consistency fix](QUALITY-DECISION-CONSISTENCY.md) moves it into `rehearsal.evaluate` for reuse by evaluation and release-cycle scoring. Its private decimal context has enough coefficient precision for the integer product, widened exponent limits and rounding traps. It neither inherits ambient precision nor changes the caller context. Existing release-category zero floors and empty-category semantics remain compatible; the hosting comparator still rejects a zero declared quality requirement. The helper lives in an existing source-bound release module, so its changes invalidate legacy managed evaluation bindings. No thresholds, prompts, datasets or recorded model outputs changed.

## Tests and reproduction

Seven authored fixture methods against parent source `e7d715fe0798a76fba08c84be56cfe47683632e8`: **four failures**, seven tests in 0.001 seconds. The candidate selection passed **76 tests in 1.798 seconds, no skips**. Coverage includes thresholds above/below 8/9, tiny positive requirements, ordinary boundaries, zero compatibility, low ambient precision/context isolation and agreement between callers. Fake endpoint/device/cost data are not real measurements.

A separate release selection initially ran 30 tests in 18.696 seconds with one Windows temporary-database cleanup error. The owned connection in `test_event_failure_rolls_back_the_state_change` was not explicitly closed. After wrapping it in `closing`, the selection passed **30 tests in 9.138 seconds, no skips**. Existing atomicity/rollback assertions are unchanged. This repairs test resource ownership, not service recovery.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_quality_threshold_precision test_quality_summary_counts test_hosting_comparison test_load_correctness_evidence test_load_performance_consistency test_production_readiness test_readiness_quality_criteria test_recovery_correctness test_recovery_deadlines
python -m unittest test_release_evidence test_release test_managed_release
python -m rehearsal.documentation_links
```

Native local checks used Python 3.14.8. Lint, configured types, browser, image, PostgreSQL and Kubernetes checks are reported by source-bound CI in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19), separately from local tests. [Provenance](../evidence/quality-threshold-provenance-2026-12-16.json) verifies 166 prior artifacts and protected inputs. [Parent CI](../evidence/quality-summary-ci-49766333686.json) belongs to the preceding source, not this implementation.

No new model quality, load, recovery, memory or cost measurement was made. No inference/GPU/WSL startup, service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Independent label review remains 0/30 and final held-out inference remains paused. Historical Arabic abstention regression, startup/network failures and [staging/enterprise acceptance](ACCEPTANCE-HANDOFF.md) remain open; overall release remains blocked.
