# Release-cycle control receipt consistency

The cycle client previously trusted a successful validation HTTP response without checking its declared approval. It also read a promotion generation without checking the active/previous route, saved approval or an independent status observation. Authored inconsistent receipts could lead to promotion requests or a successful client result. This is a client consistency weakness; the gateway's own approval, generation and artifact gates already apply, and no server-side bypass or actual bad promotion is demonstrated.

The client now strictly decodes finite JSON with unique keys and requires a typed initial active route/generation and explicit null canary. Validation must refer to the requested candidate, explicitly pass with boolean true, preserve the active route, advance the expected generation and contain a saved approval exactly matching the returned validation detail. Canonical JSON comparison preserves type differences such as true versus 1. The expected generation includes the existing extra revocation step when a prior approval is present; revalidation remains compatible. A normal explicit failed-validation response remains blocked.

Promotion must show the requested active candidate, prior active revision as its rollback target, the next integer generation, null canary and cleared approval. A separate bounded status read must match those relationships before the post-promotion workload is attempted. These checks are point-in-time controller declarations, not loaded-model/runtime attestation, signed provenance, sustained routing correctness or independent acceptance.

Malformed/unavailable validation evidence yields a failed candidate-phase result without a promotion request. Malformed, failed, lost or unconfirmed promotion evidence yields a failed promotion-phase result with `state_requires_inspection: true`; the client sends no post-probe, automatic mutation retry or guessed rollback. A transition may already have committed, including when its response is lost. Inspect actual controller state/history before intervention. Returned uncertainty results are failed trials (CLI exit 1); invalid initial state/setup still refuses execution (exit 2). External cancellation continues to propagate without additional mutations. Only after confirmed promotion does the existing post-probe failure/guarded rollback path run.

## Verification and reproduction

Twelve new methods against exact parent `5764bd7392cef43cadc9d28b2bfc7981bd2dbd38`: **12 tests / 0.074 seconds**, ten nonpassing methods, **25 assertion failures and four errors across subcases**, Windows Python 3.14.8. Old malformed-JSON/transport exceptions include incorrect failure reporting; not every nonpassing subcase is a false success. The explicit failed-validation and revalidation controls passed on the parent.

Candidate local selection: **62 tests / 1.995 seconds / one skip** (no isolated PostgreSQL service configured). Authored controller receipts and workload summaries cover typed initial state, false/numeric approvals, approval/revision disagreement, wrong generations/routes/canaries, ambiguous JSON, lost responses, independent-read mismatch/unavailability, cancellation and confirmed-promotion rollback. Existing in-process gateway integration also passed in the selection; it remains a synthetic software fixture.

Earlier positive mock fixtures now provide complete validation/approval/promotion fields and the additional status observation. Their rollback generation/action assertions remain intact; read counts reflect the new confirmation request. This is fixture-contract maintenance, not regrading model answers or relaxing quality criteria.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_release_control_receipts test_quality_cycle_inputs test_quality_rollback_confirmation test_quality_phase_journals test_workload_failure_accounting test_enterprise_staging
python -m rehearsal.documentation_links
```

[Source/input provenance](../evidence/release-receipt-provenance-2026-12-17.json) verifies **184 prior artifacts** and protected inputs. [Parent CI](../evidence/restore-manifest-ci-49990985922.json) belongs to the preceding source. Current source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No real-model or live-staging inference/release/recovery measurements were made. No GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and release blocked. Historical failures, trusted model identity and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
