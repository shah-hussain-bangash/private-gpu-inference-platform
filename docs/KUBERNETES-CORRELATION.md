# Correlating the disposable Kubernetes timeout

A later [network-namespace counter collector](NETWORK-COUNTER-DIAGNOSTICS.md) adds allowlisted before/after/final diagnostics in the owned disposable admission cluster. Missing/reset/replaced namespaces are explicit, and no counter delta is attributed to an individual probe. Existing trace/continuity gates remain unchanged.

The [12 December connection-failure analysis](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md) retains a CPU Kubernetes run with 85/86 completed requests and 42/43 correct pairs. One Arabic TCP connection timed out; route/Pod snapshots stayed unchanged and the checkpoint remained complete. The unchanged continuity assertion correctly failed. No timeout repair, language-specific cause, real-model result or staging acceptance is established.

The [retained first failure](CI-CONTINUITY-FAILURE-2026-12-07.md) and [unchanged-code repeat](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47819984989) each completed 81/82 requests and 40/41 bilingual pairs. The first timeout was English; the repeat was Arabic. The existing trace had no request IDs or transport stages sufficient to locate the delay. This follow-up adds diagnostic evidence, not a timeout fix or a lower acceptance threshold.

The repeat is now permanently retained as [raw caller trace](../evidence/kubernetes-caller-timeout-47819984989.json) and [verified provenance](../evidence/kubernetes-caller-timeout-47819984989.provenance.json), alongside the first failure. Both originally downloaded ZIP digests were checked before extraction.

## Instrumented fixture

The isolated-candidate caller adds a generated `X-Rehearsal-Probe-ID` to each synthetic request. It retains allowlisted HTTP transport events, response status, gateway-generated `X-Request-ID`, known fixture revision, first content delta and exception class where observed. A timeout before headers has no invented gateway ID. The probe still uses the original client timeout and one attempt. Other scenarios retain their existing behavior, including the separately declared worker-loss retry policy.

The follow-up also instruments authenticated fixture evaluations throughout the pod-loss drill after each anonymous-auth check. Each fixed case receives its own probe ID and transport/response metadata. The original five-second evaluator setting, case inventory and scoring are unchanged. Worker-loss evaluator behavior remains unchanged.

The disposable pod-loss manifest uses an opt-in gateway factory that refuses configurations without `REHEARSAL_CORRELATION=1` and the known loopback fixture origin. Production image entry points and real model workers are unchanged. Pure ASGI middleware records request receipt and response handoff; a context-local span forwards the probe ID to the loopback upstream and captures HTTP transport stages. The synthetic upstream fixture optionally records receipt and handoff under the same ID. Gateway observations include the gateway's own request ID, outcome and measured duration.

The shared sampler accepts optional request-header/transport/error callbacks. Default callers send the same requests as before. No prompt, output, token, raw header, URL, environment value or raw exception message is intentionally emitted. IDs are correlation metadata, not authorization credentials. Only fixed event/component/category names, bounded IDs and finite numeric measurements survive the export filter.

## Bounded capture before cleanup

`collect_correlation.sh` accepts only the named disposable CPU admission kind context with a loopback API server. It performs read-only log capture in `gpu-rehearsal`. Only filtered trace rows and a Pod-name/UID/node map are saved; raw pod logs are piped through the filter without being archived. The script reads at most 8 MiB / 20,000 log lines per container, the export retains at most 10,000 rows, and each individual span emits at most 64 events. A per-process output cap emits a limit marker. Rejected/overflow counts must be reviewed before concluding a trace is complete.

An isolated checkpoint snapshot is taken after the caller stops and before its assertion/later Pod-loss phases. Workflow cleanup also collects surviving pod traces before deleting the owned cluster, on success or failure. Capture errors remain diagnostic gaps; they do not change the original job result or turn a failed continuity assertion into a pass. Missing records cannot establish that a request was never received.

Completed sampler requests are additionally appended to a synthetic JSONL checkpoint next to the phase file. An early exit can retain these records even when the final stdout report is empty. A start record identifies the window; a finished record appears only when capture completes normally. The checkpoint caps its records with a limit marker; collection caps the file at 8 MiB. Partial/truncated records cannot supply a complete denominator or stand in for a passing final summary. Write failures are counted in a completed report and do not change request outcomes.

## First instrumented observation and capture gap

[Run 47824258397](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47824258397) tested source `1b5888cc890b0bc27b4f5ed0424637a4902545f0`. It failed **before** the final continuity assertion: post-isolation stable evaluation completed 23/24 requests, with `holdout-supplier-02-ar` returning `client_timeout` under the existing five-second evaluator configuration. The sampler's stdout file was zero bytes because the job exited before stopping it; no final pair count can be inferred.

Cleanup retained 2,093 gateway and 496 upstream trace rows, with zero rejected rows. The 123 traced gateway observations had a maximum reported duration of 104.1449 ms. These were sampler observations; the actual failed evaluation request had no probe ID in that revision. They cannot establish its cause or prove client delivery. This exposed a capture gap, rather than demonstrating a timeout repair.

The exact sanitised [artifact ZIP](../evidence/kubernetes-correlation-47824258397.zip) and [provenance summary](../evidence/kubernetes-correlation-47824258397.provenance.json) are retained; its SHA-256 matched GitHub before extraction. The new evaluator IDs and incremental checkpoint address that gap without changing either timeout or any pass criterion.

## Completed instrumented observation

[Run 47827571178](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47827571178) passed at source `ff822b57669e21390dad7d82aa15a1228a45a39a`, tested merge `b5acfb16939d5c61a0b6a2e9fdb290c3e954f638`. Engineering quality and disposable PostgreSQL CI also passed for that source. The exact [artifact ZIP](../evidence/kubernetes-correlation-47827571178.zip) and [provenance](../evidence/kubernetes-correlation-47827571178.provenance.json) are retained; the downloaded ZIP matched GitHub SHA-256 `c83731fa9fb7d7ce4da617dfcd630a0538a3cb13ffe89b4119669f8ad55c11b4`.

The isolated window completed 94/94 requests and 47/47 correct pairs, with no incomplete pairs. All 94 unique caller IDs matched exactly one gateway receipt and one upstream receipt; all gateway response IDs matched observations. The incremental checkpoint retained the same 94 completed requests, a normal finished marker and zero write errors. Export rejected zero rows. These are repeated probes of two known fixture cases, not 47 independent bilingual quality samples.

Caller completion latency was p50 37.2 ms, p95 105.4 ms and maximum 156.5 ms, using nearest-rank percentiles of completed-minus-start times. These single-host CPU fixture observations are separate from real-model GPU measurements. Each completed terminal SSE close recorded `GeneratorExit` during transport cleanup; this is not an extra failed request. Post-isolation stable evaluation matched 12/12 English and 12/12 Arabic cases and allowed; the deliberately failing candidate remained blocked.

The successful run verifies correlation and checkpoint capture on a normal path. The earlier English/Arabic caller timeouts and untraced Arabic evaluator timeout remain unexplained. No timeout/retry/quality threshold was relaxed. Instrumentation changes timing, so this observation does not prove a repair or production availability. The independently reviewed final held-out run remains pending.

## Offline audit and snapshot correction (2026-12-10)

`python -m rehearsal.correlation_audit EXTRACTED_ARTIFACT_DIRECTORY` reproduces the isolated counts, nearest-rank latency percentiles, exact one-to-one receipt joins, gateway outcome/ID matches and checkpoint agreement. It emits aggregate JSON with SHA-256 for every consumed file. Exit 0 means all consistency checks passed; exit 1 means a recorded consistency/completion check failed; exit 2 means input is malformed, unsupported, unavailable or oversized. None authorizes model promotion or independent quality acceptance.

The verifier exposed a narrower historical discrepancy: [archived run 47827571178](../evidence/kubernetes-correlation-47827571178.audit.json) has correct 94-request outcomes, times, joins and checkpoint totals, but its full diagnostic lists differ. A late HTTP generator cleanup appended `GeneratorExit` events to the same list already returned to the sampler after its checkpoint had been written. Thus the earlier statement that the checkpoint agrees means counts/outcomes, not byte-equivalent diagnostics. The archived ZIP and provenance remain unchanged; the stricter audit correctly exits 1 on it.

The probe now returns a list snapshot. Later cleanup events cannot change returned evidence, and the recorded drop count refers to that same boundary. Events after that boundary are outside the caller snapshot; gateway/upstream observations remain separate. No scheduling wait, retry, serving timeout or original assertion changes. A regression test explicitly invokes a transport callback after return. New CPU CI runs audit the isolated snapshot after the existing successful Kubernetes drill and retain the audit JSON; audit failure cannot pass the workflow. Early drill failures retain the original failure/capture behavior.

To reproduce the historical finding without a model or service:

```bash
python -m zipfile -e evidence/kubernetes-correlation-47827571178.zip /tmp/correlation-47827571178
python -m rehearsal.correlation_audit /tmp/correlation-47827571178
# Expected exit 1: checkpoint_requests_match=false; other checks pass.
python -m unittest discover -s tests -p test_correlation_audit.py -v
```

Choose a fresh extraction directory. The CLI itself never extracts archives or accesses a network. It reads at most 8 MiB per known input, at most 16 trace files and 1,000 pairs. Output includes fixed check names, numeric aggregates and input digests, without raw rows, paths or exception messages. SHA-256 establishes reproducibility, not authenticity; mutually consistent fabricated input can still pass. This audit checks the isolated caller window, not every evaluator/scenario or complete service recovery. Missing/truncated evidence cannot prove non-receipt. Original timeout causality, final held-out review/inference and staging acceptance remain pending.

## Fresh CI stopped before the audit

[Run 48499308922](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48499308922) tested snapshot/audit source `872efbf482d7ec17ca4b369defdba00177102b06` at merge `5655c30296c6a132bd79341bceb94c4dd834a55f`. Engineering and PostgreSQL CI passed, but CPU CI failed the original replacement evaluation assertion before the isolated sampler/audit. Stable and rollback evaluations each completed/matched 12/12 in both languages. The deliberate candidate correctly blocked, with the expected incorrect Arabic source answer plus an unexpected English `holdout-source-04-en` client timeout: English 11/12 completed/matched, Arabic 12/12 completed and 11/12 matched. The original assertion requiring every English request to complete remained in force.

The verified [artifact ZIP](../evidence/kubernetes-pre-isolation-failure-48499308922.zip) and [provenance/counts](../evidence/kubernetes-pre-isolation-failure-48499308922.provenance.json) are retained. Its SHA-256 is `e45fb7b3ad17d8be8603cca0a632b64d9517b312b19378ab19de4e3b16745f73`. The separate disruptive replacement caller window retained 65/98 completed attempts, 25 transport/protocol errors and eight timeouts, with 9/49 correct pairs and 6.3347 seconds from rollback marker to a correct pair. That window intentionally serves the wrong candidate and replaces the Pod; it is not isolated stable continuity or a zero-downtime result.

Correction after inspecting the actual per-case diagnostic: the failed early evaluator request **does** have probe ID `cb36cd3a95b3428fadf31033a436862d`. Its caller trace records `connection.connect_tcp.started` followed by `connection.connect_tcp.failed`, exception `ConnectTimeout`, at elapsed 5004.8778 ms. No response headers or gateway request ID were observed. The earlier missing-ID statement was incorrect. None of the 504 retained cleanup server rows matches that ID; cleanup contains the surviving rollback Pod, not the already removed candidate Pod. Missing retained rows cannot establish that a request never reached a server. The observed failure is connection establishment from the caller; the underlying network/scheduling/endpoint cause remains unproven.

This implementation run did not reach the isolated audit. The subsequent archive-head run `48500000203` passed all consistency checks with 90/90 completed requests and matching full checkpoint diagnostics, as recorded in PR #19; it remains a separate observation rather than erasure of the timeout. No assertion or timeout was relaxed.

## Replacement-stage snapshots

The pod-loss drill now captures filtered container traces and Pod identity after each early `stable`, `candidate` and `rollback` evaluation, before the next replacement can remove that Pod. Snapshots are under `replacement-STAGE-correlation/`. Existing probe IDs already cover these evaluators; no additional request, retry, model call or anonymous-auth instrumentation is added. Each snapshot uses the existing disposable-context guard, allowlist and byte/row limits. Empty isolated-phase files at these early stages mean that the isolated sampler has not started, not a zero-request success.

The evaluator exit status is preserved explicitly even if capture succeeds or fails. Diagnostic capture failure cannot turn an evaluation failure into success. A shell integration test invokes the actual observer/collector with an owned fake kubectl, verifying pre-transition Pod/log retention, redaction, refusal of a wrong cluster and preservation of an evaluator failure. Added collection can perturb timing and extends the candidate window before rollback; replacement caller timings include this diagnostic overhead and are not a matched performance comparison. This is improved evidence retention, not a connection-timeout repair. The failed request's historical trace is retained in [corrected provenance](../evidence/kubernetes-pre-isolation-failure-48499308922.provenance.json), with its original ZIP unchanged.

## Reproduce replacement-stage acceptance

`python -m rehearsal.replacement_audit EXTRACTED_ARTIFACT_DIRECTORY` verifies all three early snapshots offline. It uses the existing frozen **exposed CPU fixture** dataset and 100% per-language rehearsal policy to recompute stored decisions; it does not use the pending final held-out dataset. The expected fixture contract remains stable allow, deliberately incorrect Arabic citation candidate block, rollback allow, with all 24 requests completed per stage and only `holdout-source-01-ar` mismatching in the candidate.

The audit requires matching stage labels, anonymous 401, exact case inventory, unchanged tested revision across stages, unique probe IDs, one gateway receipt and upstream receipt with a matching gateway ID/outcome from the same retained Pod for each request, one observed serving Pod per stage, and distinct serving Pod UIDs across stages. Container/component mismatches, duplicate receipts, rejected/truncated traces and missing identities cannot pass. These are stricter evidence-consistency checks on the existing fixture contract, not changed model-quality thresholds or promotion authorization.

Output contains fixed check names, aggregates and per-input SHA-256, with no raw request/event rows, probe IDs, absolute paths or exception messages. Exit 0 means consistency passed, 1 means a check failed, and 2 means input is invalid, missing, unsupported or oversized. Reads cap each file at 8 MiB, each stage at 16 retained Pods and 32 trace files; trace filtering retains its existing row/line limits. The CLI never extracts a ZIP, contacts a service or changes release state. Consistent fabricated inputs can pass; hashes do not establish authenticity or independent acceptance. Missing rows cannot prove non-receipt.

CPU CI now runs this audit after the existing drill and isolated audit, retains `replacement-audit.json`, and fails if it does not pass. Local tests cover missing/duplicate receipts, forged stored decisions, incorrect auth status, reused Pod UID, mixed revisions, cross-stage replay, truncation, container/identity mismatch and sanitised invalid input. Example reproduction after extracting the verified run 48501783652 artifact to a fresh directory:

```bash
python -m rehearsal.replacement_audit /tmp/replacement-48501783652
python -m unittest discover -s tests -p test_replacement_audit.py -v
```

Local replay of that retained run reproduced all 72 stage joins and allow/block/allow. The [permanent input ZIP](../evidence/kubernetes-replacement-capture-48501783652.zip), [aggregate replay](../evidence/replacement-audit-48501783652.json) and [provenance](../evidence/replacement-audit-48501783652.provenance.json) retain input hashes, original source/merge revisions, verified artifact checksum and the auditor source checksum. The [evidence index](EVIDENCE-INDEX.md#reproduce-without-a-model-or-cluster) supplies checksum/extraction commands independent of expiring Actions artifacts. It is existing synthetic evidence, not a new model or staging run. Exact new CI revisions/results are recorded in PR #19. The prior connection timeout remains unresolved; final independently reviewed held-out inference and private staging acceptance remain pending.

## Interpret the evidence

Join `diagnostic.probe_id` in `isolated-stable-observations.json` to trace rows under `isolated-correlation/`. Use `pods.tsv` and the existing route snapshots to identify the stable Pod and containers. The caller's gateway response ID can also join the gateway observation. Inspect connection/header/body events, ASGI receipt/handoff and upstream observations rather than inferring the cause from HTTP status alone.

`response.first_body` and `response.finished` record ASGI application handoff, not confirmed socket delivery. A transport `*.failed` marker alone is not a failed inference: deliberate close after terminal SSE may raise `GeneratorExit`, which is now retained as a known exception class. Original filtered records cannot recover a class that was omitted. Container snapshots are sequential and may cover different instants; unmatched rows do not establish loss. `caller.first_delta` records observed content. Per-span elapsed times are meaningful within that process; monotonic timestamps are diagnostic hints in this single-host kind drill and are not evidence of synchronized clocks across production hosts. Collection and logging can perturb timing. A passing instrumented run does not retroactively repair the two original failures or establish production availability.

## Reproduce verification

```bash
python -m unittest discover -s tests -p test_rehearsal_correlation.py -v
python -m unittest discover -s tests -p test_rollout_probe.py -v
ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
bash -n rehearsal/kind_network.sh
bash -n rehearsal/collect_correlation.sh
```

Ten focused tests cover success, pre-header timeout, partial-stream timeout without retry, context isolation, upstream header propagation, a real owned ephemeral HTTP transport, bounded redacted export and refusal of unflagged/external factory configuration. The full local suite and GitHub checks are recorded separately in [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). LF attributes protect the two edited scripts for direct WSL execution; this does not explain the earlier Linux CI timeouts.

The original one-second caller setting, complete-pair continuity assertion, model-quality thresholds, routing and retries are not relaxed. Both original failures remain recorded. Final held-out review/inference, private staging and enterprise acceptance remain pending. These are deterministic CPU protocol fixtures; no new GPU quality, performance, cost or full-service-recovery evidence is implied.

Local follow-up verification: 203 tests ran (202 passed, one isolated-PostgreSQL integration skipped), ten correlation tests passed, and lint plus workflow YAML/shell syntax checks passed. Additional tests verify evaluator inventory/gate decisions and retained partial progress after cancellation. These include a real owned ephemeral HTTP transport with synthetic responses. Instrumented Kubernetes evidence and exact CI revisions are tracked in PR #19; no timeout repair is claimed before that observation.

[21 December restored-route failure](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md) adds a separate source-bound incident: caller probe `c31c86a5203e4cadbbf13110bb5d14a1` records ConnectTimeout at 5,003.9651 ms, EN 11/12 and AR 12/12 after route metadata restoration. Later continuous sampling was not reached. No common cause with earlier timeouts is established; new offline retention does not repair serving.
