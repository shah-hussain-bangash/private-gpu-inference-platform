# Local evidence hold across gateway reconstruction

Current software update: [durable primary replay intents](DURABLE-EVIDENCE-CHECKS.md) close the tested default reconstruction/dual-revocation-write gap by committing a hold before evidence reads. Earlier default-gap observations below remain historical evidence; optional fence/process scopes are preserved. Intended rollout, storage restore/power-loss, real-model and private-staging acceptance remain open.

A subsequent [process-owned approval policy](PROCESS-OWNED-APPROVALS.md) offers an opt-in tradeoff: a reconstructed gateway must issue fresh validation before candidate use. That mode blocks candidate resumption despite both failed writes in local tests. The persistent-scope journal behavior and negative controls below remain unchanged; shared/distributed acceptance is still open.

An audit-write failure previously left a stale-evidence hold only in the gateway's memory. Restoring evidence bytes and reconstructing that gateway could reuse the original approval. An optional independent SQLite journal now commits a blocked-generation ceiling before attempting primary revocation. A new process checks that ceiling before replaying approval. **Protection requires a successful journal commit. Simultaneous failure of both writes remains unprotected across restart**, as a retained negative control demonstrates.

## Contract and limits

The journal belongs to one resolved local SQLite release-state path. It has a random persistent identity, monotonic blocked-through generation and one observation event per generation. SQLite transactions serialize concurrent writers; an event-insert fault rolls back the ceiling update. The journal identity enters the release policy, so selecting a newly initialized journal cannot silently reuse old approval. A live object refuses a replaced journal identity. Paths/store-binding metadata are private and are not added to approval receipts.

Gateway construction requires an already initialized, valid journal when configured. Missing/corrupt/mismatched state or a leaf symlink refuses construction without creating/resetting a journal or opening primary release state. Shared PostgreSQL configuration is explicitly refused before connection. The unconfigured compatibility mode remains unchanged. No original release-state schema, shared database, live configuration, credential or service was migrated or modified.

On observed stale evidence, the existing process-local hold is set, then the independent journal is attempted, then the primary generation-fenced invalidation/audit transaction is attempted. A primary failure can leave approval/canary present in its database, but a committed journal blocks their reuse in a fresh gateway process using that journal. Candidate routing falls back to active. Admin promotion can still report 503 while the primary audit fault persists; the fence does not pretend revocation was committed there. Fresh validation after fault resolution advances generation and can restore eligibility through the existing quality controls. Rollback keeps its existing target/readiness/generation checks in a running gateway even if its journal later becomes unavailable.

A separate file is **logical independence**, not proof of a separate storage/failure domain. If both commits fail, only the local in-memory hold remains; the fresh-process negative control routes the synthetic candidate after bytes are restored. Multi-host/replica coordination, arbitrary journal/database restore or privileged tampering, filesystem failure and power-loss durability are not accepted. Checks are cooperative, not an atomic cross-database/evidence-file lease. Preserve journal identity and ceiling with primary state during any later approved restore; do not delete/reinitialize it to clear a hold. Missing journal data requires reconciliation. No reset/reconcile command is provided here.

## Equivalent settings now retain policy identity

Fresh-process controls exposed two representation defects: default request timeout was encoded as integer 20 before JSON reload and float 20.0 afterward; default canary success target similarly changed from 99 to 99.0. Both policy fields are now normalized to float before hashing. Numeric limits and quality thresholds are unchanged. Every final subprocess observation explicitly verifies that policy and evidence bindings match, so a refusal cannot be credited to a mismatched policy. Source/policy updates still require applicable fresh validation; old evidence is never backfilled.

## Observed local evidence — 14 December 2026

[Exact fresh-process observations](../evidence/local-evidence-fence-processes-2026-12-14.json) and [source/test/preservation ledger](../evidence/local-evidence-fence-provenance-2026-12-14.json): **14 fence tests / 27.248 s**, plus **43 related checks / 54.490 s**, all without skips, WSL Python 3.14.4. Required lint and operations-state type checks passed. Tests create only owned temporary SQLite files and copy exposed legacy fixture data. Inference copies known labels; no real model or final held-out request ran.

| Fresh Python/ASGI gateway case | Observed result |
| --- | --- |
| Equivalent JSON settings, valid fixture approval | Policy/binding match; promotion 200, candidate active, generation 2 |
| Primary audit fault; journal commit succeeds; evidence bytes restored | Promotion 503 with journal ceiling 1; active stable, primary approval retained at generation 1, zero candidate readiness/generation calls |
| Same primary failure with existing canary | Journal ceiling 2; HTTP 200 on active stable, zero candidate generations; primary canary/approval remain present |
| Both journal and primary audit writes fail | Ceiling remains -1; a new process routes candidate once after evidence restoration. **Unconditional restart protection fails** |
| No journal configured | A new process promotes the fixture candidate after restoration. Compatibility mode does not gain restart protection |

All five probes use distinct new Python processes and matching policy/evidence identities. A separate CLI inspection process reads the committed ceiling. These are cross-process state/failure controls, not a killed-worker exercise, serving availability benchmark, ingress/database restoration or service RTO. In-process assertions separately cover monotonic concurrent writers, rollback on journal-event fault/retry, explicit startup/ownership refusals, fresh validation at generation 3, promotion at 4 and rollback at 5 with the fixture journal removed. Test durations are not recovery timing.

Three unsuccessful development runs are retained: 12 tests/23.079 s with two failed fresh-process controls; a one-case diagnosis/4.448 s; and 14 tests/31.194 s with one remaining canary-policy mismatch. They led to the two numeric normalization fixes. An earlier 33-case related selection passed but had an empty release-store filename pattern; the final 43-case selection includes the actual ten store cases. No acceptance threshold was changed to obtain a pass.

All **103 prior evidence artifacts** and seven protected inputs match parent bytes. The [previous network workflow aggregate](../evidence/network-counter-workflows-49279911350.json) and [sanitized counter inputs/replay](../evidence/network-counter-ci-49279911439.json) now persist in Git with original f64d8cf source, 9d072ec merge, checksums and reproducible byte encoding. They are retained prior measurements, not new executions; the historical TCP timeout remains unresolved. Latest source/merge revisions and CI results are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Reproduce and configure later

Use the existing locked application environment. Tests do not contact staging or start a model:

```bash
python -m unittest discover -s tests -p test_evidence_fence.py -v
python -m unittest discover -s tests -p test_release_evidence.py -v
python -m unittest discover -s tests -p test_frozen_admission.py -v
python -m unittest discover -s tests -p test_managed_release.py -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

For a later authorized single-store configuration, provision a **new** private journal using the actual application filesystem paths, then add `evidence_fence: {"path":"<absolute journal path>"}` to the approved catalog. Initialization creates only the journal and does not open the bound release-state database. It refuses an existing destination. Example shapes below are not applied to any running service:

```bash
python -m platform_local.evidence_fence initialize --path /private/new-evidence-fence.sqlite --release-state /private/release.sqlite
python -m platform_local.evidence_fence inspect --path /private/new-evidence-fence.sqlite --release-state /private/release.sqlite
```

The private parent directory must already exist and be trusted; path checks are not a malicious-filesystem race boundary. Use the same journal for all local processes protecting that store; do not point a different deployment at it or treat it as a shared PostgreSQL fence. A journal that cannot be loaded blocks new gateway construction, which is an availability tradeoff requiring operator recovery planning. This implementation was not enabled on the existing console. Overall release remains blocked by independent labels/final-run authorization, contained GPU feasibility, complete real-model comparison, actual serving identity/profile, real-model/application/recovery and private staging acceptance, including the demonstrated dual-persistence failure gap.
