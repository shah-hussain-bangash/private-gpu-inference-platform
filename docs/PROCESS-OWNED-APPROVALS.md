# Process-owned candidate approvals

Current software update: [durable primary replay intents](DURABLE-EVIDENCE-CHECKS.md) close the tested default reconstruction/dual-revocation-write gap by committing a hold before evidence reads. Earlier default-gap observations below remain historical evidence; optional fence/process scopes are preserved. Intended rollout, storage restore/power-loss, real-model and private-staging acceptance remain open.

The [local fence](LOCAL-EVIDENCE-FENCE.md) demonstrated that simultaneous journal and primary audit-write failure can lose an observed hold across gateway reconstruction. A new optional policy, `approval_scope: "gateway-process"`, rejects candidate approvals issued by a different gateway instance, even when neither revocation write succeeds. It requires fresh validation after every reconstruction, including a healthy one. The default `persistent-evidence` scope retains its documented behavior and failure boundary; no running service was reconfigured.

## Ownership and state contract

A gateway instance creates a random approval-context identifier and records its creator PID privately. Successful validation stamps that context into the existing approval/detail JSON. There is no primary database migration or new credential. Client release bodies cannot set the owner or change the scope. The static scope enters release policy; the per-instance value does not, allowing equivalent-policy comparisons to distinguish ownership failure from configuration drift.

Before promotion or canary use, the existing evidence guard first requires current-instance ownership. A new instance cannot acquire the old context by reopening saved approval. A preloaded app inherited through POSIX fork also fails the creator-PID check; it cannot issue new validation receipts until rebuilt through its factory. There is no PID adoption, signalling or process discovery. The context is not an authentication token, signature or loaded-worker attestation. Existing authentication, quality/evidence/TTL/generation/canary checks remain required.

Construction does not delete saved active/previous/canary/approval state. The first use of a foreign approval follows existing audited invalidation: healthy primary persistence clears old approval/canary; if both persistence attempts fail, they remain stored but candidate routing uses the active revision. Promotion may return 503 while the audit fault persists, without candidate readiness or inference calls. An operator can repair storage, obtain fresh validation and start the applicable new rollout stage. This is an explicit availability tradeoff, not transparent canary resumption.

The operator-only release endpoint reports `approval_scope`, `approval_owner_matches` and `candidate_routing_paused_by_owner` in this mode. Those fields describe ownership only, not full model quality/readiness or every possible routing refusal. The deployed console was not changed/enabled; verify intended operator display and operational procedure before adopting the mode. Default-scope response shape remains compatible.

Use **one active local gateway instance per release store**. Shared PostgreSQL mode is refused before connection; load-balanced replicas or preloaded multiple workers are not accepted. A fresh approval in one instance is foreign to another. Rebuild each app through its process factory; do not restore/clone live process memory to imply fresh ownership. Privileged state/memory/configuration tampering, snapshot cloning, power loss and distributed coordination are outside these checks. Active/previous serving revisions are preserved rather than retroactively accepted/rolled back, and already in-flight work is not revoked.

## Observed checks — 14 December 2026

[Exact process/fork observations](../evidence/process-approval-observations-2026-12-14.json) and [source/test/preservation ledger](../evidence/process-approval-provenance-2026-12-14.json): **14 tests / 24.033 s**, plus **57 related / 84.936 s**, no skips, WSL Python 3.14.4. Required lint/type checks passed. The earlier 14-case development run passed in 22.953 s; the final run covers the clarified owner-only status field. Repeated test runs are not independent quality samples.

Four probes construct new Python/ASGI gateway processes against owned temporary SQLite state. Every probe verifies identical release-policy and evidence bindings, and a nonmatching old owner. A separate bounded native POSIX fork verifies that the parent retains ownership while its new child does not, with child exit/wait confirmation.

| Fresh gateway case | Observed result |
| --- | --- |
| Healthy construction with old approval | Promotion 409; stable active, old approval revoked, generation 2; zero candidate readiness/generation calls |
| Both writes fail, evidence bytes restored, promotion attempted | 503; stable active, generation 1, primary approval retained; zero candidate readiness/generation calls |
| Both writes fail with saved canary | HTTP 200 on active stable, generation 2; approval/canary remain stored and owner-paused; zero candidate calls |
| Faults repaired; current-instance revalidation | Old promotion 409, validation 200, new owner matches, promotion 200; candidate active at generation 4 |

The successful revalidation uses **24 label-copying responses on exposed legacy fixture cases**, not a real model or the final held-out set. A separate new frozen-mode test still rejects missing frozen requirements before readiness/generation, and the existing 17 frozen-admission tests retain actual pending-review refusals. The 57 related checks also retain the default persistent-scope negative control that resumes a candidate after dual-write failure; that finding has not been erased or relabelled as accepted.

These are local state/failure controls with real SQLite transactions, fresh processes and synthetic inference. No existing service was killed/restarted, and no inference-worker recovery, network/ingress failover, database restore, load/latency/throughput/GPU-memory or full-service RTO was measured. Test duration is not recovery timing. The four gateway probes share test machinery and are not independent bilingual labels or enterprise sign-off.

All **107 prior evidence artifacts** and seven protected inputs match parent bytes. The [previous local-fence CI aggregate](../evidence/local-evidence-fence-ci-49284694697.json) is retained with original d812b29 source / 0481d27 merge / run identities, not presented as new execution. Current remote results and exact source/merge revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Reproduce and configure later

Use the existing locked application environment:

```bash
python -m unittest discover -s tests -p test_process_approval.py -v
python -m unittest discover -s tests -p test_evidence_fence.py -v
python -m unittest discover -s tests -p test_release_evidence.py -v
python -m unittest discover -s tests -p test_frozen_admission.py -v
python -m unittest discover -s tests -p test_managed_release.py -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

A later authorized local catalog can select `"approval_scope":"gateway-process"`, optionally alongside a properly initialized local evidence journal. This does not provision state or change a live catalog. The approved process factory, single-instance rollout procedure, authenticated validation/promoter roles, writable/auditable primary state and paused-state operator visibility must be checked in that environment. Do not remove ownership data or disable the mode to reuse stale approval. Fresh frozen-mode validation replays required evidence; it does not authorize another held-out inference run.

Overall release remains blocked. The default persistence gap, multi-instance/shared coordination, real model/worker identity and contained startup, independent bilingual review and authorized final run, actual application/recovery and private staging acceptance remain open. No corpus, threshold, frozen prompt, credential or existing service changed.


[Approval ownership in operations and handover](APPROVAL-POLICY-VISIBILITY.md) now uses the running gateway assessment alongside persisted state. Foreign/inherited/unavailable ownership holds relevant controls and labels stored canaries accurately; default persistent limitations and all server gates remain. No policy was enabled or distributed durability/production acceptance claimed.


[Windows fault-fixture cleanup](WINDOWS-FAULT-FIXTURE-CLEANUP.md) closes six test-only SQLite handles explicitly while preserving transaction and fault assertions. The previously failing 38-test selection now has zero errors; runtime durability and acceptance dependencies remain open.
