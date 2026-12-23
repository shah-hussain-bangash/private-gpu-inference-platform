# Staging response contracts and role observations

## Reproduced observer failures

At parent `e6f3772b1af4cf58837a36a37a03aea1fc03faa9`, the identity collector treated truthy `result` and `active` fields as successful observations and decoded response JSON permissively. Twelve controlled MockTransport cases produced **nine false passing flags and three AttributeError crashes**. The candidate returns a failed target flag for all twelve, retains the other observations and does not crash.

| Controlled response category | Parent | Candidate |
| --- | --- | --- |
| Array/number/whitespace result; mismatched request correlation; duplicate result | Passing application flag | Failed flag |
| Array active revision; boolean generation; HTTP 202 release response | Passing operator flag | Failed flag |
| Duplicate readiness status | Passing readiness flag | Failed flag |
| Non-object readiness/application/release JSON | AttributeError | Failed target flag; remaining observations retained |

The joint wrong-model/request-ID fixture is rejected for mismatched correlation; a legitimate public model alias remains allowed. These are synthetic protocol controls, not attacks on third-party services, real identity acceptance or model-quality samples. [Parent/candidate observations](../evidence/staging-response-contract-probe-2026-12-21.json).

## Response policy

All three successful observations require HTTP **200**, one `application/json` Content-Type header (parameters allowed), a UTF-8 JSON object with unique keys and finite numbers, and no top-level `error` member. Invalid/non-object/ambiguous bodies produce false flags without exporting response content.

- Readiness: status must equal `upstream-healthy`.
- Application: result, returned model and body request ID must be nonblank valid UTF-8 strings; one nonblank request-ID header must match the body; exactly one nonblank model-revision header must be present. Duplicate correlation/provenance headers are refused.
- Operator: active revision must be nonblank UTF-8 text and generation must be a nonnegative integer, excluding booleans.

The `local-test` compatibility request can resolve to the configured public model name. This observation requires a declared nonblank model, **not** equality with that alias or independent verification of the loaded artifact. Request/body agreement and a revision header are declared consistency, not authenticated worker identity.

The finite role-probe sequence remains **seven HTTP requests**, with no automatic retry. The four denial flags still require HTTP 401/403. A false success-observation flag means the check did not pass; it does not by itself prove credentials were denied. Transport failures retain their existing abort/error behavior. HTTPX still buffers responses and uses per-request timeouts; this change does not add a body-memory bound or whole-command deadline.

**Protocol validity is separate from answer quality.** A coherent nonempty response containing an incorrect benchmark answer still passes this identity/protocol observation. Frozen bilingual criteria, semantic scoring, loaded-model provenance and intended private identity acceptance remain independent gates. No model/prompt/data/threshold or label is changed.

## Verification

Windows Python 3.14.8: **92 related tests / 22.995 s / zero failures or errors / two existing capability skips**. Seven added methods cover truthy malformed fields, correlation/header ambiguity, operator state types, invalid/nonfinite/duplicate JSON, success/error/status contradictions, valid aliases with nonmatching answers, and the complete collector CLI with valid restore but failed application observation. New cases use MockTransport; existing production-readiness checks also exercise actual in-process gateway responses through ASGITransport.

An initial **13-test / 0.712 s / four-error** run is retained as a fixture-construction finding: HTTPX's serializer rejected deliberately unpaired Unicode before invoking the collector. The fixtures were corrected to transmit escaped JSON bytes. Final tests exercise rejection by the collector. The raw private traceback was not published. [Sanitized run/provenance summary](../evidence/staging-response-contract-provenance-2026-12-21.json).

The two native skips remain real Windows symlink privilege and pre-existing POSIX-only archive directory durability. No network endpoint, live identity system or model worker was contacted by the new tests.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_staging_response_contract test_sqlite_restore_integrity test_restore_copy_budget test_production_readiness test_backup_publication test_enterprise_operations test_operations_platform test_shared_recovery test_durable_evidence_check -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Expected audit exit 1: verified retained consistency, release block.
```

Native edits are bound by exact LF hashes with measured Git revision null because testing preceded publication. [Parent SQLite-integrity CI](../evidence/sqlite-restore-integrity-ci-50800193539.json) retains its source/merge; current publication/CI are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). [Restore fidelity](SQLITE-RESTORE-INTEGRITY.md) · [Private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

Review remains 0/30, final inference paused and overall release blocked. No live source/database, existing service/settings/credential/shared-state change, GPU/model/WSL startup, new quality/serving/recovery/cost measurement, provisioning, deployment or merge. Intended private identity/network, loaded worker provenance, representative recovery and enterprise acceptance remain pending.

Later [advisory intake consistency](STAGING-EVIDENCE-INTAKE.md) strengthens consumption of identity/restore records without changing the observer policy above. Failed or absent logical restore assertions cannot pass the legacy compiler gate; historical artifacts and existing stored reviews remain separate.
