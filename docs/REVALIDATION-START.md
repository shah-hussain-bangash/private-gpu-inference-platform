# Invalidate prior approval before revalidation

Two gateway replicas could previously race: one evaluated an already-approved candidate while the other promoted it using the older approval. A deterministic test against tracked source `6d6aaaafb21423078c6d46f764620b5e411a9421` reproduced HTTP **200** for that promotion instead of the expected **409**. [Negative reproduction](../evidence/revalidation-race-reproduction.json) retains the result. No real model or private database was involved.

## Current transaction and protocol

Before calling the evaluator, the managed gateway now calls `begin_validation` in the existing shared-store transaction. It checks the requested generation, target and absence of a live canary. If an earlier approval exists, it clears that approval and records `validate_start` with a new generation. Only after the transaction commits may evaluation begin. The completion/error/cancellation record is fenced against that returned generation. Initial validation with no earlier approval keeps its original generation sequence.

| Step | Generation | Approval |
| --- | ---: | --- |
| New store | 0 | None |
| First validation succeeds | 1 | Candidate approved |
| Revalidation starts and invalidation commits | 2 | None; `validate_start` audit event |
| Revalidation completes | 3 | New approval on success; none on failure |

Clients must use returned or freshly read generations, not assume one increment per revalidation. The existing console already reads the returned state; its timeline labels the new event **Prior approval cleared**, with a pending status. No new dashboard control is added.

The earlier generation cannot promote after invalidation; a peer using the current generation has no approval and is also blocked. If promotion commits first, the stale start is rejected and never calls evaluation. The store transaction permits only one winner for a start/promotion race at a given generation.

The same transaction code applies to SQLite and PostgreSQL. No schema migration, lease, new credentials or infrastructure is required. The original running workstation dashboard is not changed by publication of this source update.

## Failure and recovery scope

An audit-write failure rolls back invalidation and generation together; the evaluator is not called, and the existing state-unavailable handler returns HTTP 503. An earlier approval may remain when this initial write cannot commit. After a successful start commit, a cancelled evaluator or missing completion record cannot restore that prior approval. Even if writing the cancellation record fails, the committed start revocation persists. The unfinished `validate_start` remains visible in audit; a later operator can retry validation using the current generation.

This is not an exclusive evaluation lease. Another replica may evaluate at the refreshed generation when no approval exists; generation fencing prevents stale completion from overwriting a newer decision. A fresh independent successful approval may subsequently allow promotion under the existing policy. Process/host loss before the start transaction commits, state-store loss/restoration, actual network-disconnect behavior and production termination/drain timing remain separate acceptance concerns. No crash, full-service recovery or RTO/RPO measurement is added here.

## Reproduce checks

```bash
python -m unittest discover -s tests -p test_revalidation_start.py -v
python -m unittest discover -s tests -p test_managed_release.py -v
python -m unittest discover -s tests -p 'test_validation*.py' -v
python -m unittest discover -s tests -v
```

Tests cover the paused-evaluator/peer-promotion race, failed initial writes preventing evaluation, atomic audit failure/rollback, persistence after reopen, initial-generation compatibility, concurrent transaction winners, ordinary evaluator errors, repeated cancellation and preservation of a newer peer approval. The first new storage-failure assertion incorrectly expected HTTP 500; it was corrected to the existing 503 contract without changing the error handler.

The enterprise CI fixture checks that the peer sees no approval **while** the evaluator is paused and retains failed/cancelled outcomes afterward through verified-TLS disposable PostgreSQL. Local tests skip this integration without the existing isolated CI configuration. [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) records exact source revisions and CI results.

Historical error/cancellation reports describe their earlier revisions; this startup revocation supersedes their limitation that an old approval remains available throughout evaluation. Frozen thresholds, model prompts, corpus/labels and review status are unchanged. Final held-out review/inference, deployment enforcement of the workstation policy and private staging/enterprise acceptance remain pending. All new evidence is software/protocol fixture evidence, not new GPU quality or serving measurements.

Local verification: 188 tests ran (187 passed, one isolated-PostgreSQL integration skipped). Existing lint, JavaScript syntax and ten managed-release tests passed. CI results are recorded separately against the committed revision.
