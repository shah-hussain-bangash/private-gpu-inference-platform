# Bounded diagnostic correlation collection

The failure-only stage snapshots added at `c2c9fbbc4745915d52721a44d724fc0858d34869` used a collector with unbounded Kubernetes commands and pod-log iteration. During a cluster fault, diagnostic capture could delay returning to the failed gate and cleanup. This is a source-identified reliability gap; no historical timeout cause is attributed to it.

## Behavior and limits

`rehearsal/collect_correlation.sh` is now a small GNU-timeout wrapper around `collect_correlation_body.sh`: TERM at **45 seconds**, force termination after another **two seconds** if needed. These are diagnostic budgets, not changed inference/request timeouts or recovery acceptance targets. The existing caller preserves the original observation/gate status when collection fails.

The body retains the admission-cluster/loopback guards and filtered file/trace allowlists. Kubernetes reads use request timeout five seconds and a foreground command timeout six seconds with one-second kill escalation. At most sixteen pod names are processed for logs; excess inventory warns and exits 2. Existing file/log byte and trace-row limits remain. Counter-helper subprocess timeouts now stay in the enclosing collector process group and have one-second escalation, so ordinary diagnostic children do not create independent timeout groups. The wrapper is Linux/POSIX tooling, not a Windows/WSL or real-model supervisor.

Timed-out body reads warn and append fixed text to `capture-errors.txt`; completion with that marker returns 1. The total deadline returns GNU timeout's nonzero outcome, normally 124 or 137 after forced termination. Already written prefixes remain; an empty/truncated file is incomplete evidence and must not be interpreted as successful capture. Missing optional phase files still remain unavailable. Other command errors and bounded snapshots do not establish exhaustive receipt coverage. A reused directory with an error marker conservatively remains incomplete; use a fresh run destination rather than deleting evidence to seek a pass.

The ordinary capture group is bounded, not arbitrary daemon/session containment, a cleanup receipt for serving processes, crash/power-loss durability or a guarantee after runner cancellation/loss. Captures can perturb a failed stage's timing. Passing held-stream gates still skip the added pre-cleanup snapshot. The [original switchback timeout](SWITCHBACK-FAILURE-CAPTURE.md) remains blocked and unresolved; missing bounded receipts do not prove network cause or non-receipt.

## Verification

Windows Python 3.14.8 selected suite: **51 tests / 0.659 s / 20 skips**. Thirty-one tests executed; seven new POSIX process tests are among the skips. Existing POSIX collector/observation and optional-environment tests remain skipped locally. Three native Git Bash syntax checks passed, without starting WSL. Linux CI must execute the new tests before this change is called verified.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_correlation_capture_bounds test_switchback_failure_evidence test_failed_admission_evidence test_correlation_audit test_replacement_audit test_network_counter_collector test_network_counters
python -m rehearsal.documentation_links
```

The new tests invoke the actual wrapper/body in owned temporary directories with command stubs. A shim asserts the production 45+2 and 6+1 argument contracts, then shortens only fixture durations to test real GNU timeout behavior: normal capture with spaces in its destination, stalled counter child with retained prefix, visible/read timeout, TERM-ignoring child forced to exit, sixteen-pod cap and wrong-context/remote-endpoint refusal. No Kubernetes or model request is sent. Existing shell tests still check that capture failure cannot replace the original gate result. Shortened fixture clocks do not constitute a 45-second live-cluster measurement.

[Provenance](../evidence/correlation-bounds-provenance-2026-12-17.json) binds sources, protected inputs and 198 preserved prior artifacts. [Prior CI aggregate](../evidence/switchback-capture-ci-50009640324.json) belongs to source `c2c9fbb`, not this source. Current tested source/merge and all workflow outcomes/skips are in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). An actual new Kubernetes capture timeout/failure is accepted as demonstrated only if observed; controlled fixtures alone do not establish that path in live Kubernetes.

No new GPU quality/load/memory/recovery/cost evidence, model/WSL startup, threshold or label change. Independent review remains **0/30**, final held-out inference **paused**, overall release **blocked**. Existing services, settings, credentials, original database and shared state preserved; no external deployment, paid provisioning or merge. [Staging/enterprise acceptance prerequisites](ACCEPTANCE-HANDOFF.md) remain open.
