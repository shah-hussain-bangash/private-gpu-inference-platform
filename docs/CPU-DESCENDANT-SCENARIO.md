# CPU descendant scenario — 14 December 2026

The fixed `cpu-descendant-v1` scenario now exercises the state that a direct process wait cannot settle: a parent exits successfully while its new-session child is still alive. The helper and Windows watchdog require a separate owned-scope population observation and deliberate scoped abort. This completes the software scenario; **native delegated-cgroup containment and abort acceptance remain pending**. No model, quality dataset, existing service or cloud resource was started or changed.

## Behavior and evidence boundaries

- The helper accepts the closed task names `cpu-timer-v1` and `cpu-descendant-v1`, with no arbitrary command/model/PID fields. The descendant duration is 2–30 seconds; the existing memory/swap/task bounds remain mandatory. The fixed isolated Python parent forks one child, which changes session, acknowledges that change through a private pipe and sleeps for the bounded duration. The parent emits a nonce-bound receipt to its exclusive worker log and exits. Handshake failure terminates/waits only its own fork child.
- Status reports direct-parent exit separately from `scope_populated`. The latter reads only the attempt's newly created owned cgroup; malformed, missing, duplicate or oversized events fail closed. The descendant receipt is bounded, strict JSON, exact-task/scope-bound and excludes process identifiers. It is cooperative consistency evidence, not independent attestation or a defense against privileged migration/file tampering.
- Descendant mode requires parent exit code zero, a valid session-change receipt and a still-populated scope. It records `descendant-observed`, then runs existing scoped cleanup. It reports `aborted-by-design`, not normal workload completion. `fixture_validation_status=passed` additionally requires helper/observer cleanup, final persistence and fixed-claim removal. A missing empty-scope/wait receipt, cancellation or failure remains failed/uncertain even if the parent exited successfully.
- Timer mode also requires an empty scope before completion. This closes the earlier direct-parent-only completion gap. The source bundle now includes the fixed fixture module, so an older helper cannot silently accept the changed contract.

The kernel specifies that children inherit their parent's cgroup, while `cgroup.events` population and `cgroup.kill` concern the scope and its descendants. Session changes therefore require scope-based supervision. See the [kernel cgroup-v2 reference](https://docs.kernel.org/admin-guide/cgroup-v2.html). This implementation does not grant authority to provision a hierarchy or migrate existing services.

## Checks performed

| Check | Result | Scope |
| --- | --- | --- |
| Descendant suite on existing workstation Linux | 4/4, 2.128 s | One real CPU process tree; three pure/simulated checks |
| Watchdog suite on Linux | 38/38, 2.579 s | Six real private-pipe cases without cgroup preparation; 32 pure/simulated checks |
| Existing containment suite on Linux | 20/20, 0.372 s | Existing fake-kernel checks and two CPU bootstrap cases |
| Windows descendant suite | 4 ran, 3 passed, 1 Linux skip; 0.004 s | No native session/cgroup acceptance |
| Windows watchdog suite | 38 ran, 28 passed, 10 Linux skips; 0.521 s | Coordinator/receipt checks |
| Project Python error lint | Passed | Required E9/F63/F7/F82 selection |

The native CPU test runs in a **new isolated subreaper process**, starts only the fixed fixture, observes the parent wait before the descendant exits, and waits the descendant as well. It prints only synthetic booleans, return codes and a fixture nonce. The [Linux subreaper contract](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html) applies only inside that new process; the test runner and existing services are unchanged. This proves session/lifetime behavior, **not cgroup membership, kernel kill delivery or Windows-to-WSL abort latency**. No actual cgroup write or kill occurred in this increment.

An initial four-test run failed (one error, 0.219 s): the embedded fixture source had an incorrectly escaped newline and could not parse. No descendant was created. The source string was corrected before the passing run; this failed experiment remains recorded in the [machine-readable report](../evidence/cpu-descendant-scenario-2026-12-14.json). No threshold or acceptance criterion changed.

Source and test digests, exact commands, prior-evidence/frozen-input preservation and limitations are in that report. It describes uncommitted test bytes subsequently published unchanged, not a clean measured Git revision. Remote CI and its tested merge revision are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Reproduction and next acceptance

```bash
python -m unittest discover -s tests -p test_cpu_descendant.py -v
python -m unittest discover -s tests -p test_workload_watchdog.py -v
python -m unittest discover -s tests -p test_cgroup_workload.py -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
```

The next complete deliverable is the [Phase A delegated CPU trial](BOUNDED-STARTUP-EXPERIMENT.md): an operator must supply and authorize a dedicated non-root cgroup-v2 parent with memory/pids delegation and migration permissions, a separate control leaf, fixed outside-WSL ownership/evidence paths, reviewed host floors, exact revision and abort owner. Use `CpuAttempt(task="cpu-descendant-v1", ...)` with an explicit duration of 2–30 seconds; retain the proposed 128 MiB/zero-swap/eight-task bounds unless separately reviewed. Require observed descendant membership/liveness, deliberate scoped abort, empty/removed scope, direct wait, persisted final receipt and cleared fixed claim. Separately exercise loss of only the newly owned observer. Do not clear an uncertain claim, restart WSL or modify shared controllers to obtain a pass.

The existing refusal-only native preflight is historical and is not a run of this new scenario. Model admission, approved host/GPU budgets, real-model recovery/release controls, independent label review, final held-out inference and private staging remain open. No serving latency, throughput, GPU-memory or recovery measurement was added; overall release remains blocked.
