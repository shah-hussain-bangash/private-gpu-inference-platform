# Synthetic document journey — development evidence

The opt-in `DocumentJourney` links a configured synthetic document, its access policy, an application request, the existing task API, a persisted gateway receipt, exact citation-span checks and a separate review decision. This closes a software integration gap beyond the earlier independent review queue. **No real model or workplace document was used; reviewer actions are simulated, and independent acceptance remains false.** The new app is not mounted in the existing dashboard/gateway or deployed anywhere.

## Request and review flow

```mermaid
flowchart LR
  A[Verified requester] --> B[Document and requester access]
  B --> C[Persist request reservation]
  C --> D[Task API: extract_fields]
  D --> E[Join completed gateway receipt]
  E --> F[Validate value and exact supporting span]
  F --> G[Await separate reviewer]
  G --> H[Atomic decision and audit event]
```

- Documents come from a trusted, bounded in-process registry. This increment supports only `synthetic-author-defined-unreviewed` sources; it has no upload, filesystem retrieval or customer-data ingestion route. Request bodies cannot supply source text, access lists, canonical facts, actor identity or model output. A trusted identity adapter must verify `inference`/`review` roles; fixture tokens are confined to the in-process rehearsal.
- Each submission requires explicit English/Arabic response language and a 32-hex application request ID. Access is checked before any gateway request and after the response; revocation blocks returned proposals. Another document reader cannot read the requester's result. Reviewers need document-specific permission and must differ from the requester, even when the requester has a review role.
- A document digest pins its source, version, field, canonical spans, provenance and access policy. The record also pins task-contract and workflow source digests, public model, expected model revision and gateway workload. Changes block stale reads/review rather than silently rebinding a request. These are trusted-process consistency checks, not signatures or independent runtime attestation.
- A new, nonstreaming task request asks for only `value` and `quote`. Its response must match the request/revision/task/language/contract headers, body ID/model and an independently read **persisted gateway observation** with the expected workload and `completed` outcome. `OperationsStore.request_receipt` is a read-only internal adapter, not a new public telemetry endpoint. HTTP response association and the configured gateway/identity channel remain trusted; this is not cryptographic proof about a compromised gateway.
- The proposal must be one strict JSON object with no duplicate/extra claims. Its value must agree with the configured structured facts without conflicts; the quote must exactly match a supporting configured span in this document. A correct value with an unrelated/subset quotation does not pass. Null value/quote is retained as an abstention; it cannot be accepted as verified content. Conflicting evidence, malformed output and unsupported claims remain blocked for correction/rejection.

The canonical facts/spans are **author-defined synthetic labels**, not independently reviewed procurement truth. The fixture backend copies these labels. A passing case therefore checks the application controls and joins, not extraction accuracy, citation generalization, Arabic answer quality, abstention quality or prompt-injection resistance. The frozen baseline/candidate prompts, quality policy and pending final corpus/review are unchanged.

## State, failures and persistence

The separate SQLite database is explicitly created outside the checkout with exclusive file creation and its own application/schema ID. Existing or foreign databases are refused; no existing gateway/database is migrated. Gateway observations in the rehearsal also use a fresh private database. Source text remains in the registry; proposal values/quotes, identities and review notes are private workflow data. Publish aggregates/opaque trace IDs, never databases or customer text.

| State | Meaning / next action |
| --- | --- |
| `pending` | Reservation persisted before gateway submission; interruption or failed final persistence can leave uncertain work. Same-ID resubmission is blocked, with no automatic inference retry. |
| `awaiting_review` | Gateway receipt joined and value/span checks passed; no acceptance until a distinct authorized reviewer decides. |
| `needs_correction` / `abstained` | Unsupported/conflicting citation or retained abstention; acceptance is refused. Rejection/escalation remains possible. |
| `failed` / `cancelled` | Sanitized application failure or cancellation retained separately from any completed gateway receipt. Cancellation is re-raised after the persistence attempt. |
| `accepted` / `rejected` | Version-checked **application** decision plus audit event committed atomically. In this rehearsal these are simulated roles, not actual human or enterprise acceptance. |

A gateway request ID can belong to only one journey record. Duplicate binding or a database failure leaves uncertainty rather than manufacturing a successful receipt. Audit insertion failure rolls back the review decision/version; retry after removing the test-only fault commits once. Stale decisions are refused. Timeout/cancellation never becomes success because cleanup or persistence later succeeds.

SQLite operations use one-second connection busy bounds; gateway submission/receipt lookup has an explicit cooperative timeout (default five seconds), with no retry loop. The API caps input at 4 KiB and gateway response at 64 KiB; the store caps reservations at 1,000. There is no production retention/archival service, distributed policy transaction, off-host audit archive, encryption/key management, state reconciliation or database failover here. Native filesystem/database calls can stall. Reopening small local databases is not restoration, process/host recovery or a measured RTO.

## Observed development checks

- Final workflow suite: **24/24 in 2.615 s**, no skips. Covers document/request isolation, forged fields, current/midflight revocation, replay, duplicate gateway binding, receipt/revision mismatch, exact spans, conflicts, abstention, malformed proposals, separate reviewer, stale state, timeout/cancellation, pending uncertainty and audit-fault rollback/retry.
- Existing task contract **18/18 in 1.405 s** and operations platform **16/16 in 15.293 s** passed without skips. Required lint and two-file mypy passed. Full publication CI and its tested merge revision are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).
- The initial 20-case suite had one failure in 1.849 s: the fixture looked up a changed source before honoring its configured output override, so the conflict test saw gateway failure instead of `needs_correction`. The fixture was corrected; the conflict criterion was preserved. Intermediate 23-case checks also passed; final results above supersede their coverage.
- One actual in-process Linux rehearsal completed **one English and one Arabic case**, two synthetic gateway calls, both joined to persisted gateway observations and simulated review decisions. Fresh read-only database checks found two gateway observations, two version-2 journey records, six audit events and `integrity_check=ok` for both files. This is one controlled case per language, not a statistical quality sample or actual human review.

[Sanitized trace](../evidence/document-journey-trace-2026-12-14.json) · [source/test hashes, preservation and commands](../evidence/document-journey-provenance-2026-12-14.json). Local checks used uncommitted source bytes; the publication verifies the same bytes against Git blobs. No clean measured Git checkout or independent authenticity is claimed. Private database files remain outside Git.

## Reproduce locally without a model

```bash
python -m unittest discover -s tests -p test_document_journey.py -v
python -m unittest discover -s tests -p test_task_contract.py -v
python -m unittest discover -s tests -p test_operations_platform.py -v
python -m rehearsal.document_journey_demo
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

The demo uses an isolated temporary directory and ASGI transport, opens no listening port and starts no model. To retain its private files, supply `--private-directory` with a **new, nonexistent** folder outside the checkout whose parent already exists. Existing namespaces are refused; never delete/clear another attempt to obtain a pass. API surfaces of the separate opt-in app are `POST /documents/{id}/requests`, `GET /requests/{id}` and `POST /requests/{id}/review`. A real identity adapter, protected gateway service identity, receipt adapter and reviewed registry are prerequisites before any integration; the fixture factory is not a production server entry point.

## Remaining acceptance

The [NAWA pilot protocol](NAWA-PILOT-ACCEPTANCE.md) still requires approved representative documents, independent facts/labels, actual named reviewers, permission lifecycle and audit policy, reviewed model/task evaluation and an authorized intended environment. Multi-document retrieval, scanning/OCR, real source ACL integration, human correction workflow, release-policy acceptance and enterprise operations remain pending. Overall release stays blocked. No new real-model baseline/candidate quality, GPU serving, recovery or cost measurement was added; independent held-out review and explicit final-run resumption remain pending.

Document consumer update (15 December 2026): [normal completion envelope required before proposal review](DOCUMENT-COMPLETION-ENVELOPE.md). Malformed/truncated/refusal/tool responses fail closed; synthetic review does not establish model or pilot acceptance.

Document failure update (15 December 2026): [verified gateway correlation retained on failed/cancelled requests](DOCUMENT-FAILURE-CORRELATION.md). Inference completion remains separate from application acceptance; unverified receipts and partial output are not promoted.
