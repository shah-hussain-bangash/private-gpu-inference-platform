# Durable evidence checks before candidate use

Subsequent [backup portability work](BACKUP-PUBLICATION-PORTABILITY.md) addresses the Windows file-flush error recorded below and separates manifest hashing from unavailable symlink privilege. Those older 39-test/two-error observations remain historical; Windows directory durability and ACL acceptance are still unverified.

The default persistent-evidence path now commits a replay intent before inspecting mutable release evidence. If a check fails or is interrupted, the pending intent survives gateway reconstruction even when the later primary revocation audit and optional independent fence both fail. This addresses the default restart/dual-write gap reproduced at parent `feaa94070a008117da2bcfe1ad3c175d3b2322fb`.

This is software/fixture evidence. Overall release remains blocked by independent labels, authorized final inference, supervised GPU feasibility, loaded identity and intended-environment acceptance.

## State and transaction contract

1. The store checks the expected release generation and existing approval, then commits a unique server-created intent in the existing approval JSON. No new table, column, credential or live migration is introduced. If this write fails, evidence replay and candidate use are refused.
2. A check encountering an existing intent cannot replace or clear it. Canary requests use the saved active revision; administrative attempts return 409 `candidate_evidence_check_pending`. There is no unbounded wait queue or automatic intent expiry.
3. After a successful routing/background replay, only the matching generation and intent receipt can clear that intent. Cancellation or failure before completion leaves a hold. File-reading threads may finish after cancellation; that alone cannot clear the marker.
4. Promotion/canary checks reserve their intent through the final store transaction. That transaction consumes the matching receipt together with the state change and existing audit event. An audit error rolls back intent removal and the state change together. This closes the check-to-transition clearing window. A confirmed ReleaseConflict gate rejection releases only its own successfully checked receipt; it does not strand an otherwise valid canary. Storage errors, audit failure and cancellation retain the hold.
5. A known previous-revision rollback remains available through its existing readiness, authorization, generation and audit gates. A fresh successful validation can supersede an abandoned intent; an older check cannot clear newer approval.

Ordinary intent bookkeeping does not renew approval time, change quality scores, advance release generation or claim a new validation. Release changes still require their existing generation/audit transaction. The protocol identifier enters policy identity; new code requires applicable fresh validation. All participating gateways must use compatible code/policy. Mixed-version rollout with old binaries that ignore the marker is not accepted.

## Retained observations

Native Windows Python 3.14.8; owned temporary SQLite state, controlled ASGI requests and synthetic label-copying backends on exposed legacy data. No existing service, model, GPU or WSL environment was started.

| Phase | Observed result |
| --- | --- |
| Published parent; identical three new fresh-process controls | 3 tests / 2.616 s / 3 failures: default promotion, default canary and dual-write canary resumed |
| Initial change | 83 / 30.170 s / 3 failed assertions / 3 skips; old expectations omitted the new marker or expected 503 instead of the earlier pending-check 409 |
| Expanded controls | 88 / 74.579 s / passed / 3 skips |
| First atomic-transition controls | 91 / 39.912 s / passed / 3 skips |
| Final implementation, including confirmed gate-rejection cleanup | 92 / 44.465 s / passed / 3 skips; 19 new methods |
| Separate wider Windows development selection, before atomic-transition refinement | 39 / 9.977 s / 2 errors; backup fsync raised bad-file-descriptor and symlink creation lacked privilege |

The wider Windows errors remain unresolved and retained; no clean Windows backup/manifest acceptance is claimed. Their Linux CI counterparts must be read separately. Native skips are unavailable symlink creation, an owned POSIX fork, and the dedicated disposable PostgreSQL fixture. The separate guarded PostgreSQL CI command extends its existing revocation-fault scenario to confirm peer promotion refusal and persisted intent after actual adapter failure/reopen. Its actual result is recorded in the publication PR, not inferred from SQLite.

The 19 new methods cover fresh-process holds with matching policy/evidence identities, both revocation writes failing, failed intent/completion writes, cancellation during replay, peer ownership, concurrent writers, generation supersession, malformed intents, rollback, atomic promotion audit failure and idempotent canary updates. Fresh-process probes explicitly verify matching policy and evidence bindings, so refusal is not credited to configuration drift. These are related controls, not independent bilingual samples or recovery timing.

[Source/preservation ledger](../evidence/durable-replay-intent-provenance-2026-12-21.json) preserves all 240 earlier artifacts and protected inputs. [Parent readiness CI](../evidence/basic-readiness-ci-50761680045.json) retains its original source/merge. Current publication source, tested merge, full-suite/fixture outcomes and skips live in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Native measurements ran before publication; source hashes identify the tested edits without inventing a measured commit.

## Operator handling

Read protected `GET /internal/releases`. A saved pending intent adds `candidate_evidence_check_pending` and, for a saved canary, `candidate_routing_paused_by_evidence_check`. These distinguish stored approval/canary state from current candidate eligibility; they are not a model readiness or ownership attestation. No public finish/clear-intent endpoint is exposed.

A concurrent healthy check can finish normally with its own receipt. If the hold is abandoned or a persistence fault occurred, preserve the evidence, inspect the release generation/history, repair the owned storage fault and obtain fresh validation. Stop a saved canary through the existing audited operation before validation. Frozen validation still refuses the actual pending-review suite. Do not edit/delete the marker, restore an older approval to clear it, or blindly repeat an operation whose commit outcome is unknown.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_durable_evidence_check test_evidence_fence test_process_approval test_release_evidence test_frozen_admission test_managed_release test_postgres_release_evidence -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Audit exit 1 is expected: retained consistency verified; release blocked.
```

## Trade-offs and remaining boundaries

Every candidate evidence check now needs primary-store writes. Contending checks conservatively hold candidate traffic and may fall back to the active revision; administrative operations can conflict. No measured throughput, zero-downtime, or production-availability improvement is claimed. No representative contention/capacity benchmark was run.

An intent is a trusted internal consistency receipt, not a credential, signature or loaded-worker attestation. Existing authorization and all evidence, TTL, generation, task/model and canary gates remain. Trusted code can complete only a matching receipt; privileged database/configuration tampering is outside this control.

Actual database durability remains a storage assumption. Power loss, corruption, a backup restored without current holds, network partitions, lost commit acknowledgement, mixed software versions and intended multi-host rollout need separate acceptance. A failed acknowledgement does not prove which database commit occurred; the current caller refuses candidate use, and later callers must inspect durable state and obtain their own successful check. Existing active/in-flight work is not retroactively revoked or accepted. There is no automatic retry, reset or process/PID adoption.

Real-model promotion/rollback, independently reviewed bilingual quality, delegated containment and supervised startup, ingress/off-host/full-service recovery, cost and private staging remain pending. Historical GPU measurements and failures are unchanged. Existing services, credentials, private settings, shared databases and other projects were preserved.
