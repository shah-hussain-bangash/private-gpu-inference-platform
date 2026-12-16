# Historical replay outcome classification

The immutable load-contract parent replay uses ordinary unittest exit 1 for a reproduced regression, but a stale fixture/source context can also terminate with exit 1 before the tests run. Exit code alone is not evidence. The new offline wrapper distinguishes these outcomes without editing the historical artifact.

`python -m rehearsal.replay_outcome` verifies the original replay file SHA-256, runs only that fixed repository-owned script with a 30-second child timeout, and checks its complete expected unittest summary: exit 1, ten tests, 17 failed subcases and three error subcases, no unexpected stdout. The JSON result preserves baseline failure and has no workload or release authority. Unexpected inventory/results, source mismatch, unavailable context or timeout return exit 2. Raw child logs and workstation paths are not printed; the reproduced stderr is digest-bound.

## Commands and checkout compatibility

```bash
python -m rehearsal.replay_outcome
# Expected exit 2 in a later checkout with changed fixture hashes.
python -m rehearsal.replay_outcome --checkout "$EXISTING_TRUSTED_PUBLICATION_CHECKOUT"
# Expected exit 1 plus expected-regressions-reproduced only in the compatible recorded context.
python -m unittest discover -s tests -p test_replay_outcome.py
```

The original compatible publication is `71b3c604e2a26f311be6be56c9a7ef7a3dc2af85`; its replay checks parent modules at `37c85ede9f2cddac53f7432bac7ffbfd2262a15c`. The selected existing checkout must have those local Git objects and exact fixtures. The wrapper never fetches, clones, creates a worktree or alters a checkout. It is not a sandbox or authenticity certificate; use a trusted repository and dependencies. Exit 1 keeps the historical failure, and exit 2 is invalid/unconfirmed setup. Neither approves release. The original [replay artifact](../evidence/load-correctness-parent-replay-2026-12-16.py) remains byte-identical.

## Observed controls

Eight synthetic unit methods passed in 0.002 seconds, Windows Python 3.14.8. Mocked process results test classification/timeout behavior and do not represent a real historical child replay. The native current-checkout command returned exit 2 because the historical fixture context no longer matches. Separately, parsing the retained previously verified publication log returns exit 1 with ten tests / 17 failures / three errors and binds its raw digest. This retained-log classification is not a fresh execution of the old suite. Missing/broken context cannot become the expected historical result merely through an exit code.

[Provenance](../evidence/replay-outcome-provenance-2026-12-16.json) records source/contract hashes, native refusal and retained-log classification; 162 prior artifacts and protected quality inputs are preserved. [Previous complete CI](../evidence/load-performance-ci-49749388815.json) belongs to source `51902d194c0fb4a93af780d1f7935b687d10ce3b`. Current source/merge and CI results are tracked in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No model, GPU, WSL, service or live request ran. Frozen labels/policy/candidate are unchanged; review remains 0/30 and final inference stays paused. This does not advance model quality, startup feasibility, raw timing/billing authenticity, recovery or staging/enterprise acceptance. No new inference/cost/memory measurement, credential/shared-state change, deployment or merge occurred. [Acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
