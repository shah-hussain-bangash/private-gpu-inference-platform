# GPU telemetry helper ownership and cleanup

`read_gpu` now uses an [owned query helper](../platform_local/gpu_query.py). The query has a five-second cooperative deadline covering process creation and communication. A separate five-second cleanup deadline covers late handle adoption, pipe draining, direct-child kill and exit confirmation. Previously communication had a timeout but the post-kill wait did not; cancellation during process creation could also lose the eventual handle.

These are local helper deadlines, not a service RTO or hard operating-system time bound. Synchronous OS calls, event-loop stalls and process creation may exceed nominal deadlines. Only the newly created direct helper is eligible for signalling; existing services, arbitrary descendants and GPU workers are not enumerated or stopped by this helper.

## Confirmed and unconfirmed outcomes

- A completed query is parsed only after its helper cleanup is confirmed. Ordinary query timeout/start failure remains a sanitised `ValueError`; the existing monitor can count it as a sample error after successful cleanup.
- An exit/pipe-confirmation timeout or wait failure raises `GpuQueryCleanupError`, a fatal `RuntimeError`. It is not silently counted as another missing sample. The serving runner's existing failure/finalization handling can retain this type and abort the attempt.
- Pending creation tasks and known process/communication/wait handles stay in a process-local registry after unconfirmed cleanup. New queries are blocked before process creation until explicit cleanup retry succeeds. `ProcessLookupError` from kill is not exit confirmation.
- Caller cancellation is preserved. Shielded tasks retain late handles/results; late errors are consumed as data instead of leaking raw background exception payloads. A query cancelled before factory delivery can be adopted and stopped later.

`pending_query_count()` reports only an aggregate. `retry_pending_cleanup()` operates on retained handles/tasks on their **original live event loop** and creates no new query. A different event loop is rejected before signalling. For example, call the following from the same async application that received the failure:

```python
from platform_local.gpu_query import pending_query_count, retry_pending_cleanup

async def retry_owned_telemetry_cleanup():
    await retry_pending_cleanup()
    return pending_query_count()
```

Do not use a new `asyncio.run` loop to recover an older loop's handles, clear the private registry to bypass a failure, or signal guessed PIDs. The state is not durable across process/loop/host loss and is not cross-process/thread coordination. A failed factory that supplies no handle relies on subprocess-library creation semantics; it does not establish an exhaustive child inventory. Operator investigation remains necessary when confirmation cannot be obtained.

## Profile boundary failure handling

The session tool checks monitor state before starting its baseline/concurrent profiles; the workstation runner checks before each load profile. If the monitor has already failed, its exception is surfaced before another profile starts. An unexpectedly completed monitor also blocks later work. This is a check **between profiles**: it does not interrupt an in-flight profile or guarantee immediate upstream cancellation. Existing request/operation timeouts and cleanup limits still apply.

The workstation runner retains a completed profile and its checkpoint, records the fatal monitor as `failure.step=gpu-monitor`, and does not start later profiles or recovery trials. The same monitor exception is not counted again as a fabricated cleanup failure. If a profile itself fails first, the existing primary/secondary failure retention remains in effect.

The session tool preserves its original benchmark error or cancellation when awaiting an already-failed monitor during cleanup. A fresh caller cancellation arriving during cleanup takes precedence. No complete session report is returned on those failures; this change does not add partial-report persistence to that tool.

At pre-fix source `8f7a9bbe0d7cc35fe817cef00ba52c856bd6aaea`, three mocked session tests recorded one failure and two errors for continued later work and masked causes; the serving boundary test also failed. The [boundary evidence](../evidence/telemetry-profile-boundaries-2026-12-11.json) retains those log digests separately from corrected results. This demonstrated unwanted work/error propagation, not an observed candidate promotion or a real GPU failure. Four [session tests](../tests/test_telemetry_profile_boundaries.py) and the serving boundary regression use mocked operations and readiness responses only—zero GPU, model or actual load requests.

```bash
python -m unittest discover -s tests -p test_telemetry_profile_boundaries.py -v
python -m unittest discover -s tests -p test_serving_retention.py -v
```

To reproduce the original failures, use a disposable checkout at the recorded pre-fix revision and copy the current boundary tests (and updated serving-retention test) into `tests`. Do not replace code in a serving checkout. Counts differ if the newer cancellation case is included; the recorded before-fix session run contained the original three tests. Frozen quality criteria and all historical model/serving measurements are unchanged; this increment performs no new hardware query or inference.

## Tests and retained failures

```bash
python -m unittest discover -s tests -p test_gpu_query.py -v
python -m unittest discover -s tests -v
python -m rehearsal.workstation_audit
# Audit expected exit 1: verified retained evidence, blocked release.
```

Ten [lifecycle tests](../tests/test_gpu_query.py) cover ordinary output, query timeout, confirmation timeout/retry, blocked replacements, caller cancellation, late creation/late factory errors, wrong-loop refusal, disappearance and wait errors, sanitised startup errors and two real disposable CPU children. CPU fixtures demonstrate direct-child exit after timeout and adoption after cancelled delivery. They do not exercise a hung NVIDIA driver, inference restart or full-service recovery. General mock deadlines are two seconds for the query and one second for cleanup; the real timeout fixture uses 0.2 seconds. Production bounds remain five seconds each.

The [provenance and failed-run ledger](../evidence/gpu-query-cleanup-provenance-2026-12-11.json) retains unsuccessful implementation work:

- An incorrectly placed loop guard caused a full 343-test run to record 10 failures, one error and one dependency skip. Most failures cascaded from retained registry state after the first cleanup failure. The [failed read-only check](../evidence/gpu-query-failed-smoke-2026-12-11.json) recorded no sample and one logically retained query. This is an implementation-guard failure, not evidence of driver failure or an OS resource leak.
- The corrected targeted run exposed an overly short **test-only 30 ms** deadline in the normal mocked case. Final fixture deadlines were separated from production deadlines; no quality policy, inference setting or production deadline was relaxed.
- The [archival reconstruction patch](../evidence/gpu-query-failed-loop-guard-2026-12-11.patch) reconstructs the failed guard's exact LF source hash from the corrected source. It is for isolated inspection only; never apply it to a serving checkout. No failed implementation was pushed or deployed.

## Read-only device observation

The [successful recheck](../evidence/gpu-query-readonly-2026-12-11.json) captured one RTX 3080 device-wide snapshot: 3,674 / 10,240 MiB used and 12% utilisation, driver 610.88. Its helper completed with zero retained queries; no hardware UUID was logged and zero model requests were sent. The report binds the candidate to base revision `caa0b75ba66c5f8c21ea3075a37b2c38a0ddd165` plus exact helper/session LF hashes; the publication/CI revision is recorded in PR #19.

This is a shared-device point observation that can include other applications. It is not a load-window peak, attributable model memory, latency/throughput measurement, cleanup proof for every OS resource or cost comparison. It does not retroactively validate the failed observation or any earlier GPU warning. Bilingual results and the original serving/restart measurements remain unchanged. Independent held-out review/final inference, real-model staged recovery and private staging/enterprise acceptance remain pending; overall quality release is still blocked.
