# Rollback with an audit-write failure

The later [dedicated PostgreSQL audit-fault fixture](POSTGRES-ROLLBACK-AUDIT-FAULT.md) exercises the actual shared-state adapter separately. Results and tested revision are recorded in draft PR #19; the original evidence below remains SQLite-only.

The disposable SQLite fault-injection test verifies that rollback cannot partly commit when writing its audit event fails. Existing store behavior already satisfies this check; this increment adds evidence and a regression test, with **no runtime fix**. It does not close real-model rollback, PostgreSQL fault-injection or full-service recovery acceptance.

## Scenario and observations

The test creates a new temporary database with three synthetic revision identities. It records approval and promotes `candidate` from `stable`, then approves `next` and starts a five-percent canary. At generation 4, the active revision is `candidate`, the rollback target is `stable`, and both the approval and live canary reference `next`. No inference observations exist; the canary traffic gate is still pending.

| Fault/action | Verified result |
| --- | --- |
| Request rollback to `next`, rather than the recorded previous revision | `rollback_target_unavailable`; state and history unchanged |
| Install a trigger rejecting only rollback audit-event insertion, then request the correct target | SQLite `IntegrityError`; the transaction does not commit |
| Open a new store instance after that failure | Active/previous revisions, generation, approval, canary and entire event history equal the pre-fault snapshot |
| Remove only the owned test trigger and retry with generation 4 | Generation 5, active `stable`, previous/approval/canary cleared |
| Reopen again | The restored state persists; exactly one rollback event records target `stable` and prior active `candidate` |
| Retry with stale generation 4 | `generation_conflict`; persisted state and history unchanged |

The pending canary traffic gate does not prevent restoring the recorded previous revision. Promotion remains subject to its existing approval/canary gates; this test does not bypass or modify them. The rollback path's gateway readiness and operator authorization checks are outside this store-level test.

## Reproduce and scope

From the repository root with project dependencies installed:

```powershell
python -m unittest discover -s tests -p test_rollback_atomicity.py -v
```

The initial targeted run passed **one test in 0.008 seconds**. Its assertions cover the combined fault/reopen/retry sequence above. These are test-asserted results, not a measured service recovery timeline. [Exact source hashes, preservation and verification](../evidence/rollback-audit-atomicity-2026-12-12.json).

Every database, trigger, revision identity and approval in this test is synthetic and temporary. No existing dashboard/database, credentials, live service, GPU, model or held-out dataset is opened for execution. SQLite transaction behavior is demonstrated; the shared store inherits the release logic, but PostgreSQL audit-write failure and connection-loss behavior were not exercised by this test. Existing PostgreSQL CI remains separate fixture coverage.

This is an in-process database exception, not a killed database/server, power-loss/disk durability test, off-host restoration, automatic failover or production RTO. No elapsed rollback/recovery claim is made. Later staging acceptance still needs approved data, independent bilingual evaluation, reliable GPU capacity, intended identity/network enforcement and a real-model promotion/persistence/rollback cycle. See the [acceptance handoff](ACCEPTANCE-HANDOFF.md).
