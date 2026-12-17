# Dashboard bilingual quality criteria

The GPU/quality report importer could not supply the explicit language floors required by the advisory compiler. At parent `79bd62f958a242779aa312a234f41895091ac777`, a linked authored session/quality pair was refused with `ValueError: Set explicit English and Arabic quality criteria.` This is a reproduced compatibility failure, not measured inference or a release bypass.

## Operator flow and trust boundary

Select GPU evidence in the production-readiness report form. Supply English and Arabic minima as decimal strings greater than zero and at most one, plus optional citation, extraction and abstention minima between zero and one. Fields start blank; neither the report nor dashboard supplies a policy default. Non-GPU imports omit these criteria. API clients must supply `quality_criteria` with `minimum_english` and `minimum_arabic`; optional keys are `minimum_citation`, `minimum_extraction`, `minimum_abstention`. Numeric JSON values, nonfinite decimals and unrelated-kind policies are refused. Category zero retains the existing generic compiler semantics, not the frozen final policy.

The browser preserves decimal text without conversion to JavaScript numbers. The validated API forwards criteria to the existing compiler, which retains stricter report floors, completion checks, category checks and policy-bound digests. Authentication and existing review consistency checks still apply. An accepted import records an advisory check; it neither promotes a release nor authenticates operator/hardware claims. Existing reviews are not rewritten.

This importer remains bound to the exposed legacy `bilingual-holdout-v1` dataset. It is not the fresh held-out final acceptance path. See [compiler semantics](READINESS-QUALITY-CRITERIA.md) and [frozen admission](FROZEN-RELEASE-ADMISSION.md).

## Reproduction and evidence

Windows Python 3.14.8: **40 selected tests passed in 0.742 seconds, no skips**, including eleven new methods. Inputs are authored metadata, not real GPU sessions. An authenticated owned SQLite/ASGI test checks missing-policy refusal, failed Arabic quality recording and unchanged active revision/generation. Other tests cover separate language floors, stricter report floors, citation/abstention checks, precision-bound digests and fixture/capture refusal. Browser smoke intercepts uploads to check exact string transport, omitted non-GPU criteria and mobile layout without storing fabricated GPU evidence. Its result is tracked separately in CI.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_gpu_intake_criteria test_readiness_quality_criteria test_production_readiness test_restore_report_intake
node --check platform_local/operations_ui/ops.js
python -m rehearsal.documentation_links
```

Compilation and JavaScript syntax passed locally. Browser smoke uses the existing POSIX socket-passing launcher and runs in Linux CI; Windows availability of Playwright alone does not validate it. [Provenance](../evidence/gpu-intake-provenance-2026-12-17.json) binds sources and 188 preserved artifacts. [Parent CI](../evidence/restore-intake-ci-49998255576.json) is not a current-source result. Current workflow/source/merge results and skips are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No new quality/load/recovery/GPU-memory/cost measurement, GPU/WSL startup, existing service/settings/credentials/shared-state change, deployment or merge. Independent labels remain pending 0/30, final inference paused and overall release blocked. The historical Arabic abstention regression and startup/recovery/network limitations remain. [Staging and enterprise acceptance](ACCEPTANCE-HANDOFF.md) still require an approved existing environment and real-model evidence.
