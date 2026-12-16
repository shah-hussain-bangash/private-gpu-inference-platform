# Correctness-bound recovery observation

A completed response can contain the wrong answer. The observer now requires the existing known English probe to complete with an exact answer before announcing/signalling the outage, and again before recording recovery. Readiness and gateway liveness alone remain insufficient.

Incorrect baseline answers stop the drill before outage instructions. After an observed outage, failed or incorrect probes continue within the existing deadline; attempt counts, outcome counts and inexact completions are retained without storing answer text. Recovery timing ends at the first completed correct probe. No timeout, polling interval or acceptance threshold was relaxed.

The readiness compiler requires explicit boolean baseline correctness and completed/correct post-outage inference, alongside the existing coherent checkpoints and target. Missing baseline evidence fails the timed-recovery gate. Its JSON reader also rejects duplicate keys and nonfinite values.

## Evidence and limitations

Six targeted regressions failed before the fix and passed afterward. The expanded Windows Python 3.14.8 selection passed 40 tests in 1.282 seconds, with no skips. Ten new test methods cover incorrect baseline/recovery, retry accounting, missing evidence, integer-versus-boolean ambiguity and duplicate JSON keys. Inputs and responses are synthetic unit fixtures; no model, GPU or service restart occurred locally. One owned SQLite test connection was explicitly closed to permit Windows temporary-file cleanup.

[Historical field inventory](../evidence/recovery-baseline-inventory-2026-12-16.json) preserves the raw report digest. The two December 11 worker restart trials recorded correct post-outage answers and 27.9569/25.066 seconds from observed unready, but did not record baseline correctness. Those original observations remain unchanged and cannot satisfy the new explicit baseline criterion retrospectively. They are worker restart observations with a live gateway, not gateway failover, database restoration, full service recovery or production RTO.

[Provenance and preserved inputs](../evidence/recovery-correctness-provenance-2026-12-16.json) bind this change. [Previous CI results](../evidence/promotion-traffic-ci-49726013672.json) apply to the parent revision; current source, tested merge and CI conclusions are reported in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Reproduce

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_recovery_correctness test_recovery test_production_readiness test_serving_retention
```

Linux CI also runs the existing separate-process protocol-fixture rehearsal. It cannot establish real-model recovery. Local Windows skips that POSIX-only rehearsal; WSL/GPU startup and all existing services/settings remain untouched. Lint and type tools are unavailable locally and remain required CI checks.

This single English functional probe is not bilingual quality evaluation. Frozen quality thresholds, the unsafe historical Arabic abstention, pending independent labels (0/30), final held-out pause, GPU feasibility failures and [staging/enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open. No new cost, latency, throughput or GPU-memory measurements were obtained.

[Recovery deadline accounting](RECOVERY-DEADLINE-ACCOUNTING.md) retains inference attempts interrupted by the observer deadline, preserves external cancellation and rejects contradictory deadline claims in readiness review. No new model or full-service recovery acceptance is implied.
