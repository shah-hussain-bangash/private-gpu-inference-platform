# Release-cycle input and entry-point integrity

The earlier exact-grading changes missed a boundary: the cycle command converted language criteria through a float before passing them to the corrected scorer. A floor just above 8/9 was weakened. A tiny positive floor became zero and was rejected. Direct cycle scoring also accepted incomplete/empty language policies, integer-like match claims and malformed receipts, or silently excluded failed rows in an unknown language.

The command now parses exact decimal language criteria directly. Both English and Arabic criteria are required, finite, positive and at most one. Direct scoring applies the same rule; category criteria must be recognized and positive. Every supplied row must have a supported language, a recognized category when present, an actual integer HTTP status, a boolean match result and string-or-null receipt/revision values. A failed HTTP response cannot claim a correct match. Malformed rows raise a sanitized `ValueError` instead of disappearing from denominators. Well-formed failures, missing receipts and empty request lists remain nonpassing evidence.

The existing release orchestration rejects malformed baseline evidence before validation/promotion. Its existing post-promotion exception handling now receives malformed-evidence errors and requests rollback to the prior revision at the observed generation. Mocked tests verify those action arguments. This does not demonstrate a real rollback, ingress recovery or transaction durability.

## Verification and reproduction

Ten authored methods replayed against exact parent `a5af7b2f0ed2bbfd7d0da8f4e12f802f500631d4` cycle source: ten tests in 0.047 seconds, nine nonpassing methods, **14 assertion failures and seven errors across subcases**. Errors include wrong exception types and a tiny floor rounded to zero; they are not model failures. The eight-method initial discovery is retained separately in private logs. The final parent replay uses the expanded test matrix and unchanged dependency source.

Candidate local selection: **44 tests / 2.119 seconds / one skip** (no configured isolated PostgreSQL service), Windows Python 3.14.8. HTTP entry uses a mocked client; release actions and sample rows are fabricated. No endpoint, real model, held-out dataset or live staging request occurred.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_quality_cycle_inputs test_quality_decision_consistency test_quality_threshold_precision test_quality_evaluation test_enterprise_staging
python -m rehearsal.documentation_links
```

[Source/input provenance](../evidence/quality-cycle-input-provenance-2026-12-16.json) verifies **170 prior artifacts** and protected inputs. [Parent CI](../evidence/quality-decision-ci-49777330365.json) validates the preceding source. Current tested source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

This is generic cycle evidence validation, not authentication or proof of complete frozen-case coverage. Existing callers that supply partial/unknown language policy or nonboolean matches must supply valid evidence. Legacy missing category fields remain compatible; required category groups still fail if absent. Recorded float display fields remain nonauthoritative. Frozen final criteria, model/prompt identity, datasets, labels and historical results are unchanged.

No new model quality, load, recovery, GPU-memory or cost measurements were made. No inference/GPU/WSL startup, service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Review remains pending 0/30, final inference paused and overall release blocked. Historical Arabic abstention regression, startup/network failures and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
