# Exact bilingual threshold comparison

This focused main-based extraction reuses the exact product comparison from broad PR #19. The generic evaluator and release checker previously relied on ambient Decimal multiplication precision. A declared floor of `0.88888888888888888888888888889` is strictly above 8/9; rounding its nine-case product could nevertheless admit eight matches. A tiny positive floor could underflow to zero and admit zero correct completed cases.

## Fresh main reproduction

Test-only source `e6a0a437c25133037ce95eecf421bc0464079637`, tested merge `7fe926a53f25cfb7f3d0067af48461fe26d935a7`, adds eleven controls to main `a6f175441ddb88dfa6e347464268d6a886499188`.

[CPU baseline CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51001715758) ran 136 tests in 3.026 s: eight failure entries, no errors and three dependency skips. Failure entries include two subtests in one ambient-context method. The evaluator returned threshold_met and the generic release checker returned allow where the authored fixtures required threshold_missed/block, both just above 8/9 and for all-wrong completed rows under a tiny positive floor. Low ambient precision also changed the decision and caller rounding flags.

The integration fixtures use the already-exposed 18-case development corpus, MockTransport or authored sample outcomes. Their report revision is a synthetic fixture value. They do not run a model, grade new real outputs, approve labels or load the pending fresh held-out set.

## Narrow arithmetic change

One helper in rehearsal.evaluate compares matched counts against the exact parsed Decimal floor. A private context has enough coefficient precision for the integer product, widened exponent limits and Inexact/Rounded traps. It neither inherits inadequate ambient precision nor changes the caller's context. Sparse tiny exponents remain Decimal values rather than expanding enormous integer ratios.

Both evaluate's threshold status and release_gate.score_threshold use the same helper. Parsing, declared floor digits, case scoring, completion requirements, per-language/category criteria, prompts and datasets remain unchanged. Existing zero-floor, unconfigured and empty-tally semantics are retained; the frozen final acceptance policy is not relaxed or replaced by those generic compatibility controls.

The helper expects valid parsed Decimal minima and integer tallies from the existing callers. This is comparison correctness, not input authenticity, label independence or model quality. New computed decisions change where old arithmetic rounded incorrectly; retained reports and stored approvals are not rewritten or replayed. Intended-deployment revision binding and release enforcement still need their own acceptance evidence.

## Reproduction and limits

In the existing CI dependency environment:

```sh
python -m unittest discover -s tests -p test_bilingual_threshold_precision.py -v
python -m unittest discover -s tests -p test_quality_evaluation.py -v
python -m unittest discover -s tests -v
```

These focused commands are reproduction instructions; no local command ran. Candidate CI must identify exact source/merge, unchanged tests and unit/browser/PostgreSQL/Kubernetes results. The eleven tests cover exact upper/lower boundaries, tiny floors, ordinary/zero/unconfigured/empty compatibility, caller context isolation and both actual consumer decisions.

[Historical broad-branch report](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/1777c664f6f3a793294f0334b1aef238f66d8d84/docs/QUALITY-THRESHOLD-PRECISION.md) remains attributed to its original source and workstation. This extraction covers evaluation/release checks, not every comparator in the broader branch, and does not claim a bypass or acceptance of frozen real-model promotion.

The new controls use synthetic transport/arithmetic fixtures; full CI also runs existing disposable network/database/container/Kubernetes checks. No local/GPU/model/WSL startup, existing service/settings/credentials/shared-state change, intended deployment or repository merge occurs. No new model quality, serving, recovery or cost measurement is made. Independent review remains 0/30, final held-out inference paused and real-worker/NAWA/private-staging acceptance pending. PR #19's separate serving timeout remains unresolved.
