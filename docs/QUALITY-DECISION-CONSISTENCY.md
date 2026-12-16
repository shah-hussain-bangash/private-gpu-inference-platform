# Consistent evaluator and release-cycle decisions

The preceding arithmetic fix covered the generic release checker and hosting comparator, but missed the evaluator status and synthetic release-cycle scoring. The evaluator could report `threshold_met` for the same 8/9 report that the corrected release checker blocked against 0.88888888888888888888888888889. The cycle scorer also rounded language, category and per-revision decisions; tiny positive criteria could underflow and admit zero matches. These are reproduced fixture defects, not new model-quality findings or demonstrated frozen-promotion bypasses.

The shared exact comparison now lives in `rehearsal.evaluate`, avoiding an import cycle. The evaluator, release checker, hosting comparator and cycle scorer use that implementation. Both its old and new modules are already covered by managed evaluation source binding. Cycle results add `minimum_exact_match` as an exact decimal string; the legacy float `minimum` remains a display field and is not used to grade results. Existing downstream consumers must use the recorded decision and exact field rather than recomputing gates from the float. Incomplete serving, measured-only and empty-cycle behavior remain distinct.

This does not make the browser's legacy numeric display fallback authoritative, authenticate endpoint metadata, or replace frozen final admission. Existing integer-count frozen quality decisions and all project thresholds, labels, datasets, prompt identities and historical results remain unchanged.

## Verification

Against parent `9fbdd93171a4dc6e87c41c6c06d2170e77b00b00`, eight new methods ran in 0.086 seconds: **six failures**. They reproduce evaluator/checker disagreement, cycle language/category failures, tiny positive floors and absent exact criterion retention; below-boundary and serving-status controls passed.

The final candidate selection passed **57 tests in 1.819 seconds**, with **one skip**: shared PostgreSQL routing requires an explicitly configured isolated service. Windows Python 3.14.8. Responses use HTTP mock transport or an authored sampler; cycle rows are fabricated. No real endpoint, model, GPU, WSL, pending held-out inference or live staging was used.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_quality_decision_consistency test_quality_threshold_precision test_quality_evaluation test_quality_summary_counts test_hosting_comparison test_readiness_quality_criteria test_enterprise_staging
python -m rehearsal.documentation_links
```

[Provenance](../evidence/quality-decision-provenance-2026-12-16.json) preserves **168 prior artifacts** plus protected inputs. [Parent CI](../evidence/quality-threshold-ci-49773450546.json) validates the previous source, not this change. Current CI, exact source/merge and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). CI rehearsals remain separate from real-model evidence and live staging.

No new quality, latency, throughput, GPU-memory, recovery or cost measurements were made. No existing service, setting, credential or shared database changed; no provisioning, deployment or merge occurred. Independent review remains pending 0/30 and final held-out inference paused. The historical Arabic abstention regression and [staging/enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open; overall release remains blocked.
