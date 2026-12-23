# Confirming release-cycle rollback state

The release cycle previously set `rolled_back` from HTTP success alone. A 200 response with a wrong revision, an empty 204, or stale release state could be reported as restored. A lost rollback response escaped without a structured outcome. Earlier mocked action-argument tests demonstrated the intended request, not restoration.

After a failed post-promotion probe, the cycle still makes one generation-guarded rollback request. It now requires both the response and a separate bounded state read to show the intended prior active revision, the next integer generation and an explicit null canary route. Ambiguous/nonfinite JSON, missing fields, changed generations, wrong routes or remaining canary routes cannot confirm restoration. HTTP rejection is recorded separately from response/state mismatch and unavailable evidence.

`rolled_back: true` now means the two observations matched. `rollback_confirmation` records `confirmed`, `http_rejected`, `response_mismatch`, `state_mismatch`, `unavailable` or `invalid_generation`; `rollback_http_status` remains null if no response arrived. The overall release trial remains failed even after confirmed rollback. Transport and decoding details are not copied into public evidence. External cancellation still propagates.

No automatic rollback retry or polling occurs. A lost response may follow an already committed transition: inspect actual release state/history before any intervention. A concurrent state change makes confirmation fail conservatively. The confirmation is a point-in-time route/generation observation, not loaded-artifact attestation, audit durability, serving correctness after rollback, sustained recovery or full-service restoration.

## Verification and reproduction

Ten expanded synthetic methods against exact parent cycle source `10b097b836ec7d39f832b5b66b4383d026153d76`: **10 tests / 0.051 seconds**, eight nonpassing methods, **17 assertion failures and one transport error across subcases**. These include the previous false success claim even on an otherwise matching receipt because no independent read/confirmation was made. The initial eight-method discovery is retained separately in private logs.

Candidate local selection: **28 tests / 1.602 seconds / one skip** (no isolated PostgreSQL service configured), Windows Python 3.14.8. Cases cover matching state, malformed/wrong receipts, concurrent state, canary routing, duplicate/nonfinite JSON, rejection, lost response, unavailable/failed state read, empty success and external cancellation. No rollback mutation is retried. The existing in-process gateway fixture verifies stable route and validate/promote/rollback audit sequence; it remains a synthetic CPU software check, not real-model recovery.

The earlier positive mocked release-cycle fixture now supplies the complete receipt and separate state read required by the stronger contract; its prior action-argument assertions are preserved. Changing this authored fixture is not regrading historic model evidence.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_quality_rollback_confirmation test_quality_cycle_inputs test_enterprise_staging
python -m rehearsal.documentation_links
```

[Source/input provenance](../evidence/quality-rollback-provenance-2026-12-16.json) verifies **172 prior artifacts** and protected inputs. [Parent CI](../evidence/quality-cycle-input-ci-49779280955.json) belongs to the preceding source. Current source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No inference/GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. No new model quality, load, recovery-time, GPU-memory or cost measurement was made. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and overall release blocked. Historical failures and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
