# Explicit operator quality criteria for advisory readiness

The generic readiness compiler previously used `min_exact_match_each_language` from the evaluation report itself. A report with a low declared threshold could therefore receive a passed quality check without an independently supplied operator floor. This was an advisory compilation weakness, not a demonstrated bypass of the managed/frozen promotion gates.

When measured private quality is supplied, `rehearsal.production_review` now requires both `--minimum-english` and `--minimum-arabic`, each a finite decimal greater than zero and at most one. Missing/invalid criteria fail compilation with exit 2. Pending-only or staging-only reviews do not require model-quality inputs. The same two floors apply to private and managed endpoints. Every request must still complete.

For each report/language, the effective minimum is the greater of the operator floor and the report's existing declared minimum. A weaker operator argument cannot lower a stricter report requirement. Category minima remain independently enforced through the existing options. Effective minima appear beside the language scores; the quality digest binds both report bytes and a canonical operator/category policy digest. Matched-hosting and attributable-cost evidence also bind that policy, and failed managed quality prevents a passed hosting comparison. Hashes establish consistency, not authenticity or independent review.

## Compatibility and commands

Existing measured-quality callers must add both language options. There is deliberately no implicit default or reuse of a report-selected floor. CLI values are operator declarations, not signed approval or accepted final policy. An empty/pending review can compile with exit 0 while acceptance remains pending; exit 0 never means production-ready. Existing baseline helpers now state their original illustrative `.9` floors explicitly, preserving their previous policy.

```bash
python -m rehearsal.production_review --revision "$TESTED_REVISION" --deployment "$DEPLOYMENT" --dataset bilingual-holdout-v1 --private-session private-session.json --private-quality private-quality.json --minimum-english "$MIN_EN" --minimum-arabic "$MIN_AR" > readiness-review.json
```

Set those variables to the intended source/deployment and agreed legacy-review criteria before using the command. It reads files only and does not invoke a model, contact staging or change serving/release state. This command is not the frozen workstation final gate. Do not convert its general decimal options into a replacement for the agreed per-case/count challenge and fresh-held-out requirements.

## Synthetic regression evidence

Windows Python 3.14.8: ten new methods. Before implementation, seven methods did not pass, with 19 assertion failures across subcases in 0.049 seconds. Three existing invariants already passed. After the fix, **40 selected tests passed in 0.829 seconds, no skips**. The initial combined run exposed an existing detail-format assertion; the original `AR 3/4 (failed)` prefix was preserved and the minimum follows it. This formatting failure was corrected before publication.

All inputs are authored fixtures, including fabricated device/session metadata; no hardware measurement or real model output is generated. Tests show a report declaring `.1` cannot pass an operator floor of `1` with one wrong Arabic answer, independent per-language floors work, stricter report requirements remain, incomplete requests still fail, managed quality cannot weaken the comparison, criteria change the digest, and CLI options are enforced. These illustrative test values do not change project acceptance thresholds.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_readiness_quality_criteria test_production_readiness test_recovery_correctness test_recovery_deadlines test_hosting_comparison
```

[Provenance](../evidence/readiness-criteria-provenance-2026-12-16.json) binds sources, protected inputs and 155 preserved artifacts. [Previous CI aggregate](../evidence/documentation-links-ci-49739601552.json) belongs to source `052db07de9b2733376fcc6dfd87359d636ec3fea`; it is not this change's test result. Current source/merge, CI results and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Lint/type tools are unavailable locally and remain CI checks.

The frozen candidate, datasets, review manifest and agreed thresholds are unchanged. The Arabic abstention regression, GPU startup failures, recovery baseline limitation and network timeouts remain. Independent review is pending 0/30; final held-out inference and GPU startup remain paused. No new quality/load/recovery/GPU-memory/cost measurement was made. [Private-staging/enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open. No service, private setting, credential, original database or shared state was changed, deployed or merged.


Dashboard bilingual report imports now require explicit operator language criteria and preserve exact decimal text through the API and policy-bound compiler. Optional category floors remain explicit. Imports are advisory and do not grant promotion authority or final held-out acceptance. See [dashboard criteria and verification](DASHBOARD-QUALITY-CRITERIA.md).
