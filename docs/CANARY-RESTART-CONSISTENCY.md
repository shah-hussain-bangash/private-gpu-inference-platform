# Preserve canary configuration across restart

A persisted rollout references its candidate even while the stable revision remains active. Before this fix, the release-store initializer required configured active/rollback revisions but omitted the persisted canary. A synthetic SQLite restart with the candidate removed was accepted. Source inspection shows the router can fall back to stable while the canary guard still looks up that absent backend; this is not a measured live incident or request-loss count.

## Startup rule

The shared initializer now refuses configuration missing any persisted canary revision, including an expired rollout. The original active/rollback checks and immutable revision fingerprints remain in force. The error is `Keep the canary revision configured until the rollout is stopped.` It contains no revision name or credential.

Initialization runs inside the existing store write transaction. A failed consistency check rolls back prospective revision inserts and leaves generation, approval, canary and history unchanged. A valid reopen preserves the exact stored rollout; it neither restarts its window nor grants a new approval. SQLite and PostgreSQL use the same initializer. No schema change, automatic stop/rollback, traffic transfer or migration is added.

## Operator recovery path

1. Restore the original candidate configuration and fingerprint alongside the active/rollback revisions; start with that consistent configuration.
2. Read current generation and stop the canary through the existing authenticated operator workflow. A stale generation remains rejected by the existing controls. A stopped rollout clears its approval and records the transition.
3. Confirm the canary is absent. Remove a candidate from later configuration only if it is not still active or required for rollback. Historical names/fingerprints remain recorded; do not reuse an alias for different artifacts.

These are instructions for a later operator action, not changes made to the running workstation dashboard. Expiration alone does not erase persisted state at initialization; use a configured guard/operator to complete the stop transition.

## Verification and limits

Four disposable SQLite tests first ran against source `419f0a2`: two passed and two failed in 0.033 s. Missing live/expired canaries were accepted. The identical test draft then passes all four in 0.017 s after the fix:

| Control | Result after fix |
| --- | --- |
| Missing live or expired canary | Startup refused; state/history and revision inventory unchanged |
| Matching full configuration | Exact rollout/history preserved; changed fingerprint still rejected |
| Explicit canary stop then removal | Reopen succeeds; generation/audit and cleared approval preserved |

Full local regression ran 434 tests in 268.634 s: 433 passed, one isolated-PostgreSQL integration skipped; existing project lint passed. The dedicated PostgreSQL CI test now checks refusal, prospective-insert rollback, unchanged state and matching reopen before its existing routing/promotion checks. PostgreSQL is unavailable locally; publication CI/tested merge revision is recorded in draft PR #19.

```bash
python -m unittest discover -s tests -p test_canary_restart.py -v
python -m unittest discover -s tests -p test_enterprise_staging.py -v
python -m unittest discover -s tests -v
ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
```

[Exact source/test hashes, negative result and preservation ledger](../evidence/canary-restart-consistency-2026-12-12.json) preserve 63 prior artifacts/four frozen inputs. Historical bilingual error analysis and the earlier strict startup decision are unchanged. No existing database or gateway was reopened or signalled; tests use synthetic model aliases and disposable state.

This is release-state software evidence, not a timed process/service recovery, real-model canary/rollback or private-staging acceptance. No model, load, recovery latency, RTO/RPO or cost measurement was added. Independent labels/final held-out inference remain pending; overall release remains blocked. [Acceptance handoff](ACCEPTANCE-HANDOFF.md).
