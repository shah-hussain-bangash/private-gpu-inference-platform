# Bounded diagnostic correlation collection

The failure-only stage snapshots added at `c2c9fbbc4745915d52721a44d724fc0858d34869` used a collector with unbounded Kubernetes commands and pod-log iteration. During a cluster fault, diagnostic capture could delay returning to the failed gate and cleanup. This is a source-identified reliability gap; no historical timeout cause is attributed to it.

## Behavior and limits

`rehearsal/collect_correlation.sh` is now a small GNU-timeout wrapper around `collect_correlation_body.sh`: a hard KILL deadline at **45 seconds** for the owned ordinary diagnostic process group. No graceful-completion claim is made. These are diagnostic budgets, not changed inference/request timeouts or recovery acceptance targets. The existing caller preserves the original observation/gate status when collection fails.

The body retains the admission-cluster/loopback guards and filtered file/trace allowlists. Kubernetes reads use request timeout five seconds and a foreground command timeout six seconds with one-second kill escalation. At most sixteen pod names are processed for logs; excess inventory warns and exits 2. Existing file/log byte and trace-row limits remain. Counter-helper subprocess timeouts now stay in the enclosing collector process group and have one-second escalation, so ordinary diagnostic children do not create independent timeout groups. The wrapper is Linux/POSIX tooling, not a Windows/WSL or real-model supervisor.

Timed-out body reads warn and append fixed text to `capture-errors.txt`; completion with that marker returns 1. The total deadline returns GNU timeout's nonzero outcome, 137 for the hard group deadline. Already written prefixes remain; an empty/truncated file is incomplete evidence and must not be interpreted as successful capture. Missing optional phase files still remain unavailable. Other command errors and bounded snapshots do not establish exhaustive receipt coverage. A reused directory with an error marker conservatively remains incomplete; use a fresh run destination rather than deleting evidence to seek a pass.

The ordinary capture group is bounded, not arbitrary daemon/session containment, a cleanup receipt for serving processes, crash/power-loss durability or a guarantee after runner cancellation/loss. Captures can perturb a failed stage's timing. Passing held-stream gates still skip the added pre-cleanup snapshot. The [original switchback timeout](SWITCHBACK-FAILURE-CAPTURE.md) remains blocked and unresolved; missing bounded receipts do not prove network cause or non-receipt.

## Retained failed implementation and correction

Initial source `a10f785655d61b50b5580d2e922e4fa1bc92702c`, merge `3d875e34debe0a4a2245bc9ce3811cef6afe236f`, failed all three CI suites: each ran 1,007 tests, with one assertion failure and three errors (4/4/7 skips). The TERM-ignoring child held an inherited output pipe after the parent exited, so the initial TERM/grace wrapper did not enforce the intended bound. The corrected wrapper uses a hard group KILL deadline. The single-command read fixture now uses exec rather than leaving an extra shell child; the separate TERM-ignoring descendant fixture remains and must pass. An existing replacement collector fixture now accepts the new request-timeout flag. No test deadline, gate, production request timeout or quality criterion was increased. [Failed-source CI aggregate](../evidence/correlation-bounds-failed-ci-50014517060.json).

These failed commands were not retried unchanged. The failed source remains in history; later green results cannot erase it. Browser, dedicated database and Kubernetes acceptance were not established by that failed revision. Updated-source Linux CI is still required.

The second source `9d547f556be09282e18a71733a0c87b457c50973`, merge `41013293d9c8f4e5b20903e96b49f1327311de95`, still failed two assertions per suite: both owned child cases stopped at the shortened two-second deadline, but direct Python subprocess results were **-9 (SIGKILL)** while tests expected shell exit **137**. The final assertion is exactly `-signal.SIGKILL`; shell callers still see 137. The separate descendant test remains. [Second failed-source aggregate](../evidence/correlation-bounds-signal-ci-50015219933.json). These are corrected signal semantics, not a widened set of passing termination outcomes or an increased deadline.

## Verification

Windows Python 3.14.8 selected suite: **53 tests / 1.101 s / 21 skips**. Thirty-two tests executed; seven new POSIX process tests are among the skips. Existing POSIX collector/observation and optional-environment tests remain skipped locally. Three native Git Bash syntax checks passed, without starting WSL. Linux CI must execute the new tests before this change is called verified.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_correlation_capture_bounds test_switchback_failure_evidence test_failed_admission_evidence test_correlation_audit test_replacement_audit test_network_counter_collector test_network_counters test_replacement_capture
python -m rehearsal.documentation_links
```

The new tests invoke the actual wrapper/body in owned temporary directories with command stubs. A shim asserts the production hard-45 and per-command 6+1 argument contracts, then shortens only fixture durations to test real GNU timeout behavior: normal capture with spaces in its destination, stalled counter child with retained prefix, visible/read timeout, TERM-ignoring child forced to exit, sixteen-pod cap and wrong-context/remote-endpoint refusal. No Kubernetes or model request is sent. Existing shell tests still check that capture failure cannot replace the original gate result. Shortened fixture clocks do not constitute a 45-second live-cluster measurement.

[Provenance](../evidence/correlation-bounds-final-provenance-2026-12-17.json) binds sources, protected inputs and 202 preserved prior artifacts. [Prior CI aggregate](../evidence/switchback-capture-ci-50009640324.json) belongs to source `c2c9fbb`, not this source. Current tested source/merge and all workflow outcomes/skips are in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). An actual new Kubernetes capture timeout/failure is accepted as demonstrated only if observed; controlled fixtures alone do not establish that path in live Kubernetes.

No new GPU quality/load/memory/recovery/cost evidence, model/WSL startup, threshold or label change. Independent review remains **0/30**, final held-out inference **paused**, overall release **blocked**. Existing services, settings, credentials, original database and shared state preserved; no external deployment, paid provisioning or merge. [Staging/enterprise acceptance prerequisites](ACCEPTANCE-HANDOFF.md) remain open.


[Capture-marker audit controls](CAPTURE-MARKER-AUDITS.md) block explicit error or incomplete-capture sentinels even when request receipts match. Marker bytes are digest-bound without content export; legacy marker absence is not proof of completeness. Original quality gates, failures and acceptance dependencies remain unchanged.
