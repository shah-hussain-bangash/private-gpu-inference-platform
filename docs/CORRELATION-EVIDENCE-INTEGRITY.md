# Correlation evidence integrity

## Observed validation weakness

At parent source `f32130e47e43f32210604eb38fe801dcaa564746`, the offline isolated/replacement auditors and trace-log filter used the default JSON decoder. Duplicate keys silently kept their last value. A synthetic record containing both `"outcome":"client_timeout"` and `"outcome":"completed"` could therefore audit as successful when its other records matched the last value. Duplicate checkpoint types and trace events had the same ambiguity. Boolean schema versions and nonfinite values in ignored metadata could also pass selected paths.

Seven new regression tests produced **14 failing subcases in 0.117 s** against that parent. This demonstrates malformed-input acceptance, not tampering in any historical artifact. All retained valid failure evidence continues to decode.

The candidate reuses the existing strict evidence decoder across whole caller/report/trace files, checkpoint lines and individual prefixed trace-log records. It rejects duplicate decoded keys (including escaped equivalents), NaN, infinities and float overflow at any depth. Isolated caller/trace schema versions require integer 1, excluding booleans. Invalid whole-file input returns sanitized CLI exit **2** without echoing content or paths. The log filter rejects/counts malformed rows; rejected or truncated exports cannot satisfy the existing audit checks.

No request timeout, retry, workload, language criterion, frozen policy or release threshold changed. This prevents ambiguous evidence from being silently reinterpreted; it does not authenticate a writer or independently attest an artifact. A consistently forged, well-formed bundle remains outside this control. Existing checksums/joins are consistency evidence.

## Latest retained network failure

[CPU run 49471007539](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49471007539) failed its unchanged isolated stable-traffic gate at source `f32130e47e43f32210604eb38fe801dcaa564746`, merge `02b15a07133f5e48025bed3462e8da0a07c0222f`. Its unit suite passed 710 tests with six skips; the Kubernetes scenario then recorded **81/82 completed requests**, **40/41 correct pairs**, no completed wrong answers. English completed 41/41; Arabic 40/41. The deliberate faulty candidate was correctly blocked (EN 12/12, AR 11/12); stable and rollback checks each matched 12/12 per language.

The Arabic stable request hit `ConnectTimeout` after **1.0028 s**, with `connection.connect_tcp.failed`, no observed response headers and no matching server receipt in the retained snapshot. Completed-request latency (n=81, nearest rank from rounded caller timestamps, timeout excluded): p50 **22.2 ms**, p95 **47.5 ms**, max **92.7 ms**. These are synthetic CPU/Kubernetes caller observations, not real-model capacity or recovery measurements.

Offline replay under the strict decoder still returns **exit 1 / passed false**. It retains 82 unique probe IDs, 81 gateway-ID/outcome joins, 2,709 trace rows, zero rejected/truncation indicators and matching checkpoint start/request/finish records. Missing receipt does not prove nonreceipt. All ten tracked aggregate counter deltas were zero in caller/gateway/node snapshots; this cannot establish network health or identify the cause. The earlier December 12 ConnectTimeout and [prior uninstrumented promotion timeout](PROMOTION-PROBE-DIAGNOSTICS.md) remain separate observations with no established common cause.

The workflow stopped before promotion and later recovery stages. New promotion diagnostics therefore remain pending Kubernetes integration at that source. No unchanged workflow was retried to obtain green results; this milestone adds strict parsing, regression coverage and retained evidence. Current-source CI and exact tested merge are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

The [selected four-input archive](../evidence/kubernetes-correlation-49471007539.zip) preserves original caller/checkpoint/filtered-trace bytes. It exports only synthetic IDs, allowed metadata, event classes and timings, excluding network inventory, addresses, raw logs, payloads, credentials and workstation data. This selected ZIP has a different hash from the full GitHub archive, retained privately and verified against its published SHA-256. [Provenance and both archive identities](../evidence/correlation-json-provenance-2026-12-15.json) Â· [prior publication CI aggregate](../evidence/promotion-diagnostics-ci-49471007562.json).

## Verification and reproduction

The focused seven tests passed after the fix (**0.066 s**). The expanded selection, including a regression that replays the retained incomplete run, passed **41 tests / 0.859 s / no skips**, Windows Python 3.14.8. Existing correct fixture/CLI tests continue to pass; ambiguous inputs return exit 2, and valid incomplete traffic remains exit 1.

One intermediate 40-test run failed in the existing owned loopback test because it cleared Windows `SystemRoot` before OpenSSL first-use initialization. Fresh child processes reproduced SSL-context failure with an empty environment and success preserving only `SystemRoot`. The test now retains that OS prerequisite while clearing other inherited settings; no host environment or credentials were changed. The corrected selection passed 40/40 (0.807 s), and the owned loopback test also passed alone (0.086 s). This was a test setup issue, not the Kubernetes timeout's cause. The loopback test exercises actual owned TCP with synthetic bytes; no existing listener/service was touched.

```powershell
python -m unittest discover -s tests -p test_correlation_json_integrity.py -v
$env:PYTHONPATH='tests'
python -m unittest test_correlation_json_integrity test_correlation_audit test_replacement_audit test_rehearsal_correlation test_promotion_diagnostics test_rollout_probe
```

For a direct offline replay, extract the fixed repository-owned selected ZIP into a new empty local directory, then run:

```powershell
python -m rehearsal.correlation_audit <selected-snapshot-directory>
# Expected exit 1: retained failure, not invalid input or repaired traffic.
```

No GPU startup, WSL lifecycle action, held-out inference, service restart, shared-state migration or external deployment occurred. Frozen inputs and pending independent review (0/30) are preserved. Private staging remains unavailable; [acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open. No production-ready, independently accepted or cost-advantage claim follows.
