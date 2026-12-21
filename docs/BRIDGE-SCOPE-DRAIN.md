# Scope validation while draining interrupted CPU helper replies

Cleanup previously drained an outstanding reply through sequence/run/schema checks but skipped the scope checks applied by normal requests. A late successful prepare could leave the bridge's scope unset; missing/invalid scope or a changed known scope could be discarded, followed by an incorrectly confirmed cleanup. Parent source: `c0991a615f367f4325a279aa48f3dae3f342b20c`.

Normal requests and drained replies now share the same scope validator. A valid late prepare binds its created scope before abort/exit. A failed prepare that created a scope also binds it; a refused prepare with no scope remains cleanable. Successful preparation without a scope, malformed scope and changes to an established scope fail the protocol. An invalid drain retains the pending response and sends no new RPC. An abort against a different scope cannot confirm remote cleanup.

The bridge may still terminate/wait its own launcher on failure, but that does not prove remote scope cleanup. It returns unconfirmed, which the existing coordinator uses to retain the blocking claim. Raw replies and exception messages are not added to cleanup reports. Public identities/digests remain consistency metadata under a trusted private-pipe/host contract, not execution authentication.

## Reproduced before and after

Native Windows Python 3.14.8, 21 December 2026:

| Selection | Result |
| --- | --- |
| Initial seven scope-drain tests, before implementation | 7 / 0.008 s / five failures / no skips |
| Final scope-drain, watchdog and host-monitor selection | 77 / 0.686 s / zero failures/errors / ten Linux-only skips |

Before-fix failures include four incorrectly confirmed malformed/mismatched cases and one missing scope-binding assertion. The final suite adds an actual request/tick interruption before the late reply is drained, plus failed-prepare/created-scope coverage. All nine new scope tests run on Windows and Linux; helper replies, process waits and reader state are simulated. No real helper, WSL inventory/start, cgroup, model, gateway or existing-service action ran. These are protocol controls, not kernel containment or recovery timing. An intermediate post-fix selection passed 75 / 0.663 s with ten skips before the last two tests were added; it is not an independent quality sample.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Source/test/preservation ledger](../evidence/bridge-scope-drain-provenance-2026-12-21.json), [parent CI](../evidence/watchdog-finalization-ci-50738202319.json), [current source/merge and CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Remaining acceptance

The helper remains CPU-only. Actual delegated containment and observer-loss trial, real-model ownership/startup/admission, independent bilingual review and explicitly resumed final inference remain pending. Network-timeout cause, persistent-approval restart/distributed behavior and application/private-staging acceptance remain open. No quality threshold, frozen input, existing service/configuration/credential or shared state changed; no provisioning, deployment or merge. Overall release remains blocked.

See [watchdog architecture/operations](EXTERNAL-WATCHDOG-BRIDGE.md), [file-finalization behavior](WATCHDOG-FINALIZATION.md) and [acceptance handoff](ACCEPTANCE-HANDOFF.md).
