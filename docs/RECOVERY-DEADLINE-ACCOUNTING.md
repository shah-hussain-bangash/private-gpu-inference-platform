# Recovery deadline and interrupted-request accounting

The recovery observer previously updated attempt/outcome counters only after an inference probe returned. A probe interrupted by the overall observation deadline could therefore disappear from the report or leave a previous answer as the latest outcome. Baseline interruptions similarly left their outcome unspecified. This finding is about measurement completeness, not a new recovery success.

The observer now counts each recovery probe before awaiting it. If its own deadline cancels that request, it records `observer_deadline`, sets exact match to `null` and retains the attempt in outcome counts. `deadline_exceeded` is true only when the observer's own timeout context expired. Earlier returned failures/inexact completions remain counted. Baseline interruptions also record `observer_deadline`; waiting for health/readiness/outage does not invent an inference request. No recovery completion checkpoint or successful timing is created on deadline expiry.

External cancellation continues to propagate as cancellation. Unrelated `TimeoutError` exceptions propagate rather than being silently misclassified as the observer's deadline. This does not establish remote cancellation acknowledgement, resource release or durable evidence after a process crash: those require separate controls. No raw answer text is added to reports.

The readiness compiler refuses an explicit true or ambiguous deadline flag even if the report otherwise says recovered. For compatibility with the immediately preceding report format, absent `deadline_exceeded` is allowed only under the existing completed/correct baseline and post-outage checks, coherent timing and target. Absence does not prove an interruption-free history. Historical reports are not backfilled.

## Local regression evidence

Windows Python 3.14.8, no GPU, no services started. The eight observer tests before implementation had four assertion failures and three errors (seven nonpassing methods); external cancellation already passed. The separate two-method readiness regression had four failing subcases (true, integer zero, null and string false). After the fix, the expanded selection passed **50 tests in 1.574 seconds, no skips**. Ten new methods cover deadline stage, retained previous errors, no invented attempts, positive completion, cancellation and review handling.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_recovery_deadlines test_recovery_correctness test_recovery test_production_readiness test_serving_retention
```

The first draft of the new mock omitted the required event-stream content type; that setup failure was corrected before the recorded baseline. Private before/after logs retain the distinction. Unit deadline/poll values are 40 ms/1 ms; production CLI defaults and quality thresholds are unchanged. Lint/type tools are unavailable locally and remain CI checks. The POSIX process rehearsal is left to CI rather than starting WSL.

## Source-bound evidence and acceptance limits

[Provenance](../evidence/recovery-deadline-provenance-2026-12-16.json) records source hashes, preserved prior artifacts and protected input hashes. [Parent CI](../evidence/recovery-correctness-ci-49729056836.json) and its [CPU loopback report](../evidence/recovery-loopback-49729056849.json) belong to `aeab4e7febd2d97d880491ea4054f633033b9464` / merge `9eaf8a12a23d823b35031b3cade35e19539c8278`, not this change. Its 0.5022-second observation was a synthetic worker restart with correct baseline and post-outage answers. The raw CI ZIP digest is `4279176cb11f6949654b161ef05dcc04462a2fe1f83db292c27ffc15528f8171` (artifact 16967725442). Current source/merge and CI conclusions are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No new real-model quality, throughput, latency, GPU-memory or cost measurement was made. This control does not close actual worker/gateway/ingress/database/off-host/full-service recovery acceptance. The historical Arabic abstention regression, unresolved network timeouts and GPU startup failures remain. Independent label review is pending at 0/30; final held-out inference remains paused. [Staging prerequisites](ACCEPTANCE-HANDOFF.md) are unchanged. No existing service, credential, private setting, original database, deployment or shared state was changed.
