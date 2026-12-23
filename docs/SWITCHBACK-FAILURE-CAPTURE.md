# Retained switchback timeout and diagnostic capture

Source `002abdc2cbfd0f706d92e238c8f34d05771fe6d2`, tested merge `d28c8b5a0e8aea43486eb62d74c4dda4583ac17e`, [CPU run 50007490994](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50007490994): 990 tests passed with seven skips, then the held-stream switchback fresh-request gate blocked. EN completed/matched **11/12**, AR **12/12**. English extraction `holdout-supplier-01-en`, probe `9bf1c20f3ce847a782580170869616ed`, records `connection.connect_tcp.failed`, `ConnectTimeout`, **5006.2054 ms**, before headers. The failing report is synthetic CPU fixture evidence, not real-model quality or private staging.

The original final snapshot's four filtered gateway/upstream traces contain no matching failed probe, with zero exporter-rejected/overflow rows. Bounded absence does not prove non-receipt, network cause, server health, language-specific behavior or a repair. Separate earlier audits passed: isolated 86/86, continuous promotion 332/332, replacement stages consistent. These cover different windows. The held-stream switchback output is empty; its completion and later retirement/interruption stages were not established. All three independent audit steps still ran after the failure.

## Targeted engineering change

Previously `observe_release` captured immediate snapshots only for stable/candidate/rollback replacement stages. Other stages relied on final capture after exit cleanup. The collector also omitted held-stream marker files. On the owned disposable admission-cluster scenario, blocked/failed stream-promotion, stream-switchback, after-retirement, before-pod-loss and after-pod-loss observations now invoke the existing read-only filtered collector before returning to the caller's unchanged gate assertion. Snapshots use `release-<stage>-correlation`; they occur after observation, not atomically at the failed request. Existing replacement captures remain separate.

Passing gates do not invoke this added capture inside held-stream timing windows. Collection failure emits a diagnostic warning and preserves the original observation status; it cannot turn a block into allow. Fixed marker allowlist now includes `kind-held-promotion-phases.json`, `kind-held-switchback-phases.json` and `kind-interrupted-stream-phases.json`. Missing files remain empty/unavailable, not invented successful observations. Existing context/loopback guards, file/log bounds and trace filtering remain. No general log, credential, payload, environment or arbitrary-path capture was added. Worker-loss scenario is excluded from the admission-cluster collector. No timeout, request retry, quality floor or completion gate changed.

## Permanent evidence and reproduction

[Selected original-byte archive](../evidence/kubernetes-switchback-failure-50007490994.zip), SHA-256 `a2e443dd7018a4e3707c0bfe3d0bb503a13f71bcc94376170c4f8834e0a4fccb`: exactly five files, failed report wrapper and four final filtered traces. The report contains public synthetic case IDs, outcomes and caller diagnostics; traces were rechecked through the existing allowlist filter. No prompt/answer text, credentials or addresses are selected. Extract only those known paths into a fresh private directory; archive content must not choose arbitrary output paths.

[Original gate replay](../evidence/switchback-gate-block-50007490994.json) equals the stored original gate and remains **block**. The unchanged release checker uses the recorded merge, exposed legacy `bilingual-holdout-v1`, protocol-fixture environment, budget 16 and language minima 1. It does not read or run the fresh pending held-out set. Full original ZIP remains private, SHA-256 `87e79080b3eea7adafacc0067f4620833b422ce287c21c167dc22670860f5ad6`; the selected archive preserves its five exact member byte strings independently of seven-day GitHub retention. [Failed-source CI aggregate](../evidence/acceptance-checkpoint-ci-50007490994.json).

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_switchback_failure_evidence test_failed_admission_evidence test_promotion_traffic_gate test_correlation_audit test_replacement_audit test_correlation_json_integrity
python -m rehearsal.documentation_links
```

Windows Python 3.14.8: **45 tests / 0.997 s / seven skips**. Ten new methods: three archive/replay checks execute locally; seven POSIX methods are deferred to Linux CI. Those tests execute the actual observation function with owned command stubs and the actual collector with a disposable fake kubectl: blocked-stage snapshots, capture failures, preserved nonzero observation status, unchanged replacement behavior, no worker-cluster calls, passing-stage capture exclusion and fixed marker export. These are shell fixtures, not Kubernetes or model acceptance. Both shell syntax checks passed using native Git Bash; no WSL startup. [Provenance](../evidence/switchback-capture-provenance-2026-12-17.json) preserves 194 prior artifacts and protected inputs. Current source/merge, CI and skips are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

The new collection branch is exercised with controlled stubs; actual failure-triggered collection in a new Kubernetes run is demonstrated only if such a failure occurs. A later passing run cannot validate timeout causality or repair the retained failure. This is changed diagnostic instrumentation, not an unchanged retry for green.

No new GPU/model/load/recovery/cost measurement or workstation/WSL startup. Frozen candidate, criteria and labels unchanged; review **0/30**, final inference **paused**, overall release **blocked**. Existing services, original dashboard/database, settings, credentials and shared state preserved; no provisioning, external deployment or merge. [Acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open. Next causal investigation requires retained per-request network evidence; aggregate counters and absent bounded receipts alone are insufficient.


[Bounded diagnostic capture](CORRELATION-CAPTURE-BOUNDS.md) adds a collector-group deadline, per-command kill escalation, a sixteen-pod log cap and explicit timeout markers. Partial evidence and original gate outcomes remain; this is diagnostic process control, not serving recovery or a network-cause fix.
