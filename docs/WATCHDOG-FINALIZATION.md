# CPU watchdog finalization after evidence failure

The Windows coordinator retained its fixed claim after final journal persistence failed, but skipped closing the journal and claim handles. A journal-open collision and a helper-stderr close failure also skipped later handle cleanup. Three targeted checks against parent source `5ce55d32f2c660beaa2cb99efc1b90bea6e12d85` reproduced these failures: **3 tests / 0.052 s / three assertion failures**, no skips. Private raw logs remain outside Git.

Final evidence persistence, each owned file close and claim removal now have separate failure handling. Every created file gets a close attempt even after an earlier write/close fails or is cancelled. Errors expose only exception class and fixed file role. The first finalization error remains recorded; cancellation is re-raised after the remaining close attempts. A close attempt that fails is not a confirmed handle closure.

The fixed claim is removed only after helper/observer cleanup confirmation, successful final evidence persistence, all file closes and claim identity verification. A failed write/close retains the claim, reports cleanup unconfirmed and cannot produce a passing fixture result. Closing handles does not clear the claim, authorize overlap or repair uncertain remote cleanup. Existing evidence is never overwritten. A final journal event alone remains insufficient acceptance.

## Observed native Windows checks

Python 3.14.8, 21 December 2026: **68 tests / 0.706 s / ten Linux-only skips / zero failures or errors**, selecting watchdog, host-monitor guard and Windows-monitor modules. New coverage checks journal-open collision, independent file-close failure and cancellation during close; the existing journal-failure test now requires closed handles. Underlying helper/observer and failure signals are simulated in coordinator tests. Native temporary files are real. No WSL inventory, helper/model start, cgroup change or existing-service action ran.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

The earlier intermediate watchdog-only run passed 40 tests / 0.545 s with ten skips before the final cancellation test was added; it is not the final selection or an independent quality sample. Linux CI exercises its supported CPU private-pipe cases. [Current source/merge and CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19), [provenance](../evidence/watchdog-finalization-provenance-2026-12-21.json), [parent CI](../evidence/windows-fault-cleanup-ci-50734688687.json).

## Scope and remaining acceptance

This repairs local CPU coordinator file lifetime, not real-model supervision, kernel containment, crash/power-loss durability or full-service recovery. The final record is written before file closure; authoritative completion still requires the returned report and matching claim outcome. If closure is interrupted or uncertain, reconcile the retained claim manually; do not delete it to retry.

Independent bilingual review remains pending 0/30, final inference paused, release blocked. Frozen labels/policy/prompts, existing services/configuration/credentials and earlier failures are unchanged. GPU fit/owned startup, network-timeout cause, persistent-approval restart/distributed durability, representative application and private staging acceptance remain open. See [watchdog architecture and operations](EXTERNAL-WATCHDOG-BRIDGE.md) and [acceptance handoff](ACCEPTANCE-HANDOFF.md).
