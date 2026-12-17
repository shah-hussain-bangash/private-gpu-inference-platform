# Frozen workstation evidence admission

The managed gateway now has a separate `frozen-workstation-v1` admission mode. It replays the existing frozen quality/provenance checker against an operator-pinned final suite before recording approval, promoting or admitting/routing canary traffic. It starts **no evaluation or model process**. With the real manifest still pending, admission is blocked and the active revision is preserved.

This is evidence admission with a **declared serving mapping**, not live worker attestation or production acceptance. It does not prove that a worker actually serves the declared weights/runtime or applies the frozen prompt, nor that the new task/document instructions are equivalent to that prompt. Existing services/configuration were not changed. Legacy rehearsal remains the compatibility default; enabling this mode and its deployment requirement is an explicit reviewed configuration step.

## Configuration and binding

`PlatformConfig.release_quality_mode` is either `legacy-rehearsal` or `frozen-workstation-v1`. Frozen mode never falls back to legacy evaluation. Every candidate needs its own entry in `frozen_quality`; an unmapped revision is blocked. A safe incomplete configuration is:

```json
{"release_quality_mode": "frozen-workstation-v1", "frozen_quality": {}}
```

It preserves serving state but cannot approve/promote a candidate. After actual independent review and an authorized completed final run, a trusted/signed catalog must supply these fields for each mapped revision:

| Field | Required identity |
| --- | --- |
| `suite_path` | Absolute private report path outside the checkout; no HTTP upload/path override |
| `suite_sha256` | Exact final suite bytes |
| `review_sha256` | Exact independently approved review manifest bytes |
| `evaluation_git_revision` | Full tested source revision recorded by the suite |
| `serving_fingerprint` | Existing canonical fingerprint of the intended serving revision's catalog fields, excluding upstream credential environment name |
| `model_manifest_sha256` | Canonical digest of the suite's `model_files` mapping |
| `runtime_snapshot_sha256` | Canonical digest of its `runtime_before` snapshot |

These mappings are trusted declarations, not proof about a live endpoint. Digest calculation uses `platform_local.release_evidence.canonical_digest` for the two structured mappings; it does not rewrite evidence. Do not manufacture a suite/review or fill dummy hashes to obtain acceptance. No actual eligible final suite is available here.

`PLATFORM_REQUIRE_FROZEN_ADMISSION=1` makes the normal managed-server factory reject a legacy-mode catalog before gateway/database initialization. It does not create/modify a catalog, enable itself in an existing deployment, verify a human's identity or constrain privileged callers using the Python builder directly. Use the existing signed-catalog, identity and private-network controls in any later authorized environment. The mode is exposed to authenticated release readers; private suite paths are omitted from approval/policy metadata.

## Admission and stale evidence

- Fixed v1 hashes pin the agreed policy, freeze, challenge, held-out corpus and archived baseline reference. Changing thresholds/data and recomputing internal links cannot silently redefine this mode. Verifier/source versions also join the release policy.
- Exact review digest, unambiguous JSON and `require_review` must pass before the private suite is opened. The actual manifest remains **pending, 0/30 reviewed pairs**. No review file or label was changed.
- Suite digest, evaluated revision and model/runtime mapping must match. The existing decision checker then verifies **all 11 required gates**: challenge, held-out, source integrity, review capture/timing, baseline prompt, generation observations, baseline artifacts, inference settings, baseline runtime/hardware, runtime stability and completed execution. Missing, false or truthy non-Boolean gate flags are rejected. Counts/criteria remain 8/9 challenge and 27/30 held-out per language, with existing citation/abstention/no-regression/completion requirements unchanged.
- Approval stores a bounded evidence receipt and decision digest, not raw answers, labels, private paths or reviewer notes. Current suite/review/contract/source bytes are rechecked during replay, before candidate operations and after readiness. Legacy approvals cannot be reused in frozen mode; release request bodies cannot downgrade modes.
- Drift uses the existing generation-fenced audit invalidation and process-local hold. Candidate traffic falls back to active when evidence disappears; rollback remains available under its original checks. A failed durable invalidation still needs manual reconciliation before restart/replica reuse. Filesystem checks and database updates are cooperative, not an atomic artifact lease.

This guard concerns admission of a candidate. It does not retroactively validate the configured initial/active revision, automatically roll it back, enforce frozen quality on arbitrary chat/task prompts, or attest production identities. Approved bootstrap/serving configuration, actual prompt/profile application and live worker verification remain acceptance dependencies.

## Checks and actual outcome

Final suite: **17/17 in 8.788 s**, no skips; it covers actual pending-review refusal, missing mappings, digest/model/runtime/source/contract mismatches, all 11 gate flags, strict review JSON, stale approval/canary replay, readiness races, rollback, legacy-mode rejection and the deployment-factory requirement. **Positive paths deliberately stub the review/checker protocol** and use fabricated private metadata. They neither approve labels nor show a real suite passing. Project artifacts stay unchanged. Earlier 15/16-test iterations passed before coverage was expanded. Legacy evidence regression checks also passed 16/16 in 45.548 s; current full CI and tested revision are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

The [actual refusal-only trace](../evidence/frozen-admission-refusal-2026-12-14.json) uses the real pending manifest, no checker stubs and an uninvoked synthetic backend. Missing requirement and pending review both return validation **422**, promotion **409** and canary **409**. Both databases retain stable active state, generation one and no approval/canary. Readiness/generation counters stay **zero**, and no final suite exists. A second rehearsal after strict JSON hardening exited successfully; its captured stdout was truncated by tooling, so retained output from the first rehearsal was checked against the final run's read-only database records. No raw final transcript or independent authenticity is claimed. [Source/test/preservation ledger](../evidence/frozen-admission-provenance-2026-12-14.json).

The prior [PostgreSQL revocation aggregate](../evidence/postgres-evidence-revocation-49260390952.json) is now retained independently of artifact expiry. It is from source `5b9e4432643267ec4bd2598cecc5a628d2536939`, tested merge `86fbffc23269c52715e5ca1144c8adff4ea1ae21`, CI run `49260390952`, job `151552593973`: 2/2 native fixture tests, verified TLS, SQLSTATE `P0001` on the injected audit fault, unchanged state/history, then one persisted revocation at generation three. It is synthetic transaction evidence, not a new frozen-quality run, database recovery or current staging acceptance.

## Reproduce without inference

```bash
python -m unittest discover -s tests -p test_frozen_admission.py -v
python -m unittest discover -s tests -p test_release_evidence.py -v
python -m rehearsal.frozen_admission_demo
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

The demo uses a private temporary namespace, in-process ASGI clients and the unchanged pending review. Optional `--private-directory` must name a new outside-checkout folder; no existing namespace is adopted. It opens no listening port and creates no live staging/cloud resource. Do not change real labels, review, thresholds, private settings or credentials to reproduce refusals.

Overall release remains **blocked**. Actual independent review and explicit final-run resumption, authorized containment/startup, a real final comparison, verified serving/prompt/runtime mapping, real-model canary/rollback/recovery, human document workflow and private staging are still pending. No new real-model quality, serving, GPU-memory, recovery or cost result is claimed.
