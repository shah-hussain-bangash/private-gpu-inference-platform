# GPU Operations and NAWA acceptance record

A [synthetic document workflow](SYNTHETIC-DOCUMENT-JOURNEY.md) now joins document/access identity, application and persisted gateway request/revision/task receipts, exact canonical citation spans and simulated distinct-role review. This is development evidence only: the fixture backend copies author-defined unreviewed facts and both accepted records explicitly retain independent_acceptance=false. Actual approved workplace documents, external ACL/identity integration, named reviewers and model/task evaluation remain required.

The [explicit caller task contract](KNOWN-TASK-CONTRACT.md) supplies an opt-in platform boundary for extraction/cited answers. Its synthetic checks do not accept this pilot. Before a document journey, bind an approved synthetic/de-identified document and its permissions to application request ID, gateway request/revision/task-contract receipt, source span verification and a named human review decision. No private document or existing workplace integration was accessed in this increment.

This template records checks for one approved staging deployment and one workplace pilot. Fill in results after each run. Keep source quotations, credentials, and customer identifiers in the approved workplace environment.

## Staging preflight

| Field | Approved value or reference |
| --- | --- |
| Cloud project, region, and Kubernetes namespace | |
| Approved runner and deployment reviewer | |
| Git commit, gateway image digest, and signed catalog digest | |
| Stable and candidate model revisions | |
| Private gateway and NAWA deployment references | |
| Application owner and approved test dataset version | |
| English and Arabic overall minimums | |
| Extraction, citation, and abstention minimums | |
| Capacity, latency, and recovery targets | |

Use the repository's [enterprise staging runbook](ENTERPRISE-STAGING.md). Save the server-side dry-run result before requesting the staging apply. Record the exact deployment revision in every evidence file.

## Staging evidence

| Check | Evidence to retain | Result and reference |
| --- | --- | --- |
| Bilingual candidate quality | English and Arabic attempted, completed, and exact-match counts for each task. Record the dataset digest and approvals or blocks. | |
| Canary and rollback | Traffic percentage, sample count, error rate, p95 latency, release generation, and time to return to stable. | |
| Identity and private routing | Approved role checks, denied anonymous and cross-role requests, and network isolation evidence. | |
| Alert delivery | Test incident, expected destination, delivery timestamp, and acknowledgement. | |
| PostgreSQL and audit recovery | Isolated restore target, recovery time and data loss, and access to the independent audit archive. | |
| NAWA correlation | Match the application request ID and serving revision with completed gateway telemetry. | |
| Cost | Actual attributable charges and successful requests for the same comparison window. | |

## Workplace pilot

The procurement owner approves a bounded set of representative English and Arabic quotations and an answer key before the pilot. Include the document types and scan quality that matter in the workplace. Use the same fields and scoring rules for the existing review process and the NAWA-assisted process. Counterbalance which process reviewers use first where feasible and record corrections and escalation time in both arms.

| Measure | Existing process | NAWA-assisted | Evidence |
| --- | ---: | ---: | --- |
| Documents and reviewers by language | | | |
| Median and p95 active review time per document | | | |
| Verified field and source accuracy by language | | | |
| Manual corrections and unresolved cases | | | |
| Actual attributable cost per completed document | | | |

Compute time saved per document from paired review timings. Report counts and language splits with the results. Register exclusions or changes to the protocol. Record the application, platform, and operations owners' decision and any unresolved issue before expanding the pilot. Publish only approved aggregate results.

Document consumer update (15 December 2026): [normal completion envelope required before proposal review](DOCUMENT-COMPLETION-ENVELOPE.md). Malformed/truncated/refusal/tool responses fail closed; synthetic review does not establish model or pilot acceptance.

Document failure update (15 December 2026): [verified gateway correlation retained on failed/cancelled requests](DOCUMENT-FAILURE-CORRELATION.md). Inference completion remains separate from application acceptance; unverified receipts and partial output are not promoted.
