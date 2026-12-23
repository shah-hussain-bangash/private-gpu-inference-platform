# Consistent advisory staging evidence intake

## Reproduced downstream gap

At parent `fde9bb506b4316ef18131afded8d5876a0e92552`, the advisory readiness compiler used only three legacy restore flags. Synthetic records with failed schema/content/sequence flags, missing logical proof, impossible state/count summaries or unsupported metadata still produced a passed restore check. Non-object identity/restore records raised AttributeError.

The parent probe records **eleven false passing restore classifications and two malformed-record crashes**. Candidate classification is **seven failed restore checks and six explicit ValueError input rejections**; none of the thirteen passes. [Parent/candidate observations](../evidence/staging-intake-probe-2026-12-21.json).

The records deliberately contain an `operator-approved-staging` declaration to exercise intake. No approved environment, credentials or live service was used. These are controlled evidence-consistency cases, not actual staging failures or independently accepted measurements.

## Current intake policy

The existing schema version remains integer **1**, excluding booleans. Identity must contain exactly the seven known boolean observations. Restore requires typed legacy flags, an explicit generation (nonnegative integer or null for failed/incomplete observations), and nonnegative integer row counts including every known platform table.

A restore check can pass only when:

- All legacy and schema/content/sequence flags are true.
- Generation is present and non-null; exactly one release-state row and at least one revision are reported.
- Logical comparison scope is supported; producer and intake share the unchanged scope constant.
- Integer comparison limits are within the existing 128-table/100,000-row ceilings.
- Checked-table count covers the reported table counts and stays within its table ceiling; summed reported rows fit the row ceiling.

False observations and well-typed contradictory summaries remain **failed checks**, preserving the record and digest. Unsupported versions/scopes, partial logical proof, malformed shapes and boolean/decimal counters are **invalid input**, not completed measurements.

Legacy receipts with no logical proof remain readable but produce a failed current restore check with an explicit missing-evidence detail. No logical flags are invented or backfilled. Original artifacts and their pinned historical classifications remain retained; existing stored reviews are not migrated or overwritten.

The compiler emits descriptions of **reported assertions**, not statements that the intended environment was independently accepted. A false identity flag remains failed. This update does not authenticate reported flags, attest loaded worker/source state, validate hidden rowids/physical bytes, promote models, revoke gateway approvals or establish production recovery. Optional copy-budget metadata is not a timing acceptance input here. [Producer fidelity scope](SQLITE-RESTORE-INTEGRITY.md) · [Role-observer policy](STAGING-RESPONSE-CONTRACT.md).

## Observed local verification

Windows Python 3.14.8: **100 related tests / 24.305 s / zero failures or errors / two existing capability skips**. Eight new methods verify current collector receipts, each logical failure despite true legacy flags, retained legacy inputs, inconsistent state/counts, malformed shapes/types, supported scope/limits, valid failure retention and exact file-digest/decision changes through the public file-building entry point.

The file test first compiles a consistent temporary record, then changes its content proof: the reread record becomes failed with the new exact input digest. A mismatched target revision is refused. This tests advisory compilation, not release-store persistence or actual approval revocation. Source temporary databases and input objects remain unchanged by compilation.

The initial related 14-test selection passed before the final 100-test run. Native skips remain actual Windows symlink privilege and pre-existing POSIX-only archive directory durability. No model, network endpoint or real staging environment was exercised by the new controls.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_staging_evidence_intake test_staging_response_contract test_sqlite_restore_integrity test_restore_copy_budget test_production_readiness test_backup_publication test_enterprise_operations test_operations_platform test_shared_recovery test_durable_evidence_check -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Expected audit exit 1: verified retained consistency, release block.
```

[Source/preservation ledger](../evidence/staging-intake-provenance-2026-12-21.json) binds the pre-publication native edits by LF hashes; measured Git revision remains null. [Parent response-contract CI](../evidence/staging-response-contract-ci-50803297558.json) keeps its original source/merge and 1,157-test results. Current publication/CI are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

Independent review remains 0/30, final inference paused and overall release blocked. No frozen quality criterion, model/prompt/dataset, existing service/settings/credentials/shared state, GPU/model/WSL, paid resources, deployment or merge changed. No new quality/serving/GPU-memory/recovery-RTO/cost measurement. Intended private identity/network, worker provenance, representative/off-host recovery and enterprise acceptance remain pending.

Implementation-source CI (`5fec940` / tested merge `d8db441`) passed every unit selection, engineering and PostgreSQL workflows, but [CPU switchback acceptance failed](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md). A restored-route English ConnectTimeout blocks that gate; this intake milestone does not diagnose or repair its cause. The archive/documentation-only follow-up skips an unchanged CI rerun and preserves the failed result.
