# Approval ownership in operations and handover

At source `3be56857acd1317595329eeb75af79ab0a91ed89`, `GET /internal/releases` exposed optional process-owner status, but the operations overview used persisted canary state without that assessment. The console could label a stored split as active traffic after gateway reconstruction even while the existing process-owned guard held candidate routing. This was an operator-visibility/control integration gap, not a newly demonstrated server promotion bypass.

## Shared read-only assessment

`ProcessApproval.summary` computes only scope, approval-present, owner-match, process-rebuild, fresh-validation and candidate-ownership-hold fields. It exports no session identifier or PID, performs no I/O and changes no approval. The existing release status endpoint keeps its compatible field shape and uses that same assessment in process-owned mode. The operations overview and reader-authorized handover now include an `approval_policy` object evaluated against their sampled release state.

Default `persistent-evidence` configuration is unchanged. It reports process ownership as not applicable and the console explicitly describes its restart/replica limitation when revocation persistence fails. The optional `gateway-process` mode remains one active local gateway per release store; shared PostgreSQL, multiple active instances and inherited preloaded worker contexts are not newly supported. No mode was enabled or reconfigured in an existing service.

In process-owned mode, the console distinguishes fresh validation after gateway reconstruction, process-factory rebuild after an inherited context, current owner, and absent approval. Stored canaries held by ownership are labelled as stored/held, rather than a percentage of new traffic. Unknown or malformed policy metadata is unavailable; start/update split and promotion controls remain disabled. Validation is also held for unavailable policy or an inherited process context. Stopping a stored rollout and rollback remain separate existing operator actions. A configured normal split is labelled configured, not a measured traffic-share guarantee.

Ownership is one condition only. Matching ownership does not pass quality, evidence integrity, TTL, canary samples, readiness or private staging. Frontend disabling is not an authorization boundary; existing server-side checks remain authoritative. The overview is a sampled read and may age; generation checks still protect subsequent mutations. Reads do not revoke stored state or repair storage faults.

## Verification

Windows Python 3.14.8 selected **30 tests / 4.217 s / one POSIX-fork skip**, including eight new methods. Five test pure ownership summaries, missing/foreign/current/inherited contexts and absence of private identifiers. Three use owned SQLite/ASGI: default response compatibility, reader protection, real synthetic legacy validation plus a stored canary, reconstruction of only the owned test app, and consistent overview/handover hold fields with unchanged state/history. The test's label-copying CPU answers are not bilingual independent acceptance or real-model rollout evidence.

An expanded native run of 38 tests / 9.970 s / one skip reported **three Windows temporary-SQLite cleanup errors** in existing fault/restart fixtures, with no assertion failures. The selected tests above do not replace that finding; full Linux CI must run those fixtures. Raw temporary-path logs stay private. No WSL/model or existing service was started/restarted to work around the result.

Local Chromium transport fixtures passed foreign owner, inherited process, unavailable metadata and persistent limitation states, with **zero release writes, zero page-script errors and no mobile overflow at 390×844**. Browser metadata is intercepted; actual backend app-reconstruction behavior is tested separately through SQLite/ASGI. An initial browser check used a hidden refresh control; it now uses the visible workspace menu. A subsequent check caught a normal canary route label under unavailable metadata; that label was corrected before the successful run. [Sanitized CPU-demo screenshot](images/approval-policy-console.png).

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_approval_policy_visibility test_operations_platform test_process_approval.ProcessOwnershipTests
node --check platform_local/operations_ui/ops.js
python -m rehearsal.documentation_links
```

[Provenance](../evidence/approval-policy-visibility-provenance-2026-12-17.json) binds source, protected inputs and 211 prior artifacts. [Prior CI](../evidence/development-plan-ui-ci-50052554850.json) belongs to source `3be5685`, not this source. Current source/merge, full CI results and skips are in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

The default simultaneous-persistence-failure limitation and historical network timeout remain; no distributed durability fix is claimed. Frozen candidate/criteria/labels unchanged, review **0/30**, final inference **paused**, overall release **blocked**. No new real-model quality/load/memory/recovery/cost or live-staging acceptance. Original services, settings, credentials/database/shared state preserved; no paid provisioning, external deployment or merge. [Process-owned policy](PROCESS-OWNED-APPROVALS.md) · [Acceptance dependencies](ACCEPTANCE-HANDOFF.md).
