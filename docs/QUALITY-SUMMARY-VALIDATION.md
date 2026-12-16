# Quality-summary counts and exact threshold identity

The standalone hosting comparator previously accepted boolean values as integer-like counts. Fractional counts could also pass a low declared threshold, and a zero threshold could make zero quality matches technically eligible. These are summary-validation weaknesses, not demonstrated bypasses of frozen promotion.

Each English/Arabic `attempted`, `completed` and `matched` count must now be an actual integer, excluding booleans, floats and numeric strings. Counts must remain ordered, nonnegative and nonempty. Declared comparison quality minima must be finite, greater than zero and at most one. Zero-quality requirements are invalid, not an accepted quality result. Valid wrong/incomplete integer observations remain failures under the existing criteria.

Threshold comparison now uses the same decimal interpretation as eligibility: JSON 0.9 and string "0.90" compare equally. Canonicalization removes insignificant trailing zeros without rounding significant digits. More precise genuinely different thresholds remain different, and advisory operator/category policy digests use this exact canonicalization too. Frozen acceptance thresholds, prompts, datasets and candidate are unchanged; this does not regrade model outputs.

## Verification and reproduction

Nine new synthetic methods cover boolean/fractional/noninteger counters, zero criteria, equivalent representations, different and high-precision thresholds, valid controls, advisory policy digest and sanitized CLI invalid-input handling. All device, cost and quality metadata are authored fixtures, not actual model outputs or charges.

The corrected current fixture suite replayed against exact parent modules at `1537f3549917035c1b011514bd5d91b7197dc894` had six nonpassing methods: seven assertion failures and eight errors across subcases, 0.014 seconds. Some malformed types raised the wrong exception; those errors are not model quality failures. The initial eight-method discovery log remains private and separate. The final expanded selection passed **69 tests in 0.866 seconds**, Windows Python 3.14.8, no skips.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_quality_summary_counts test_hosting_comparison test_load_correctness_evidence test_load_performance_consistency test_production_readiness test_readiness_quality_criteria test_recovery_correctness test_recovery_deadlines
python -m rehearsal.documentation_links
```

[Source/protected-input provenance](../evidence/quality-summary-provenance-2026-12-16.json) preserves 164 prior artifacts. [Previous CI](../evidence/replay-outcome-ci-49758512415.json) belongs to the parent source, not this change. Current source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Existing malformed custom summaries now require actual corrected evidence; do not manufacture historical counts. This is consistency validation, not independently labelled quality or authenticated measurement provenance.

No inference, GPU/WSL startup, service/private-setting/credential/shared-state change, deployment or merge occurred. No new model quality, capacity, recovery, memory or cost measurement was made. Independent label review remains 0/30; final inference remains paused. The historical Arabic abstention regression, startup/network failures and [staging/enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open. No cost advantage is established by authored fixture values.
