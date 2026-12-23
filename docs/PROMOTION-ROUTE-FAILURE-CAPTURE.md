# Early promotion route failure capture

Prepared 22 December 2026 against source `91af7dfeaadca849206956cf32537924b64a8bb2`. This is CPU rehearsal instrumentation; the [retained switchback failure](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md) and its [original archive](../evidence/kubernetes-admission-failure-50807079501.zip) remain unchanged and unresolved.

## Observed gap and change

The retained run failed at `promotion-restored`: EN 11/12 and AR 12/12 completed, with one English caller ConnectTimeout after 5,003.9651 ms. Matching restored route metadata did not establish serving recovery. The existing failure-only correlation branch covered later held-stream and Pod-loss stages, but omitted `promotion-preflight`, `promotion-live` and `promotion-restored`. Consequently that early failure had no corresponding immediate stage capture.

`observe_release` now includes those three fixed stages in its existing failure-only branch. In the `pod-loss` admission rehearsal, a nonzero observation exit or a gate decision other than `allow` invokes the existing read-only collector before the caller's gate assertion and teardown. Destinations remain `release-<stage>-correlation`. A passing observation/gate adds no collection. The separate worker-loss scenario does not invoke the admission-cluster collector.

The existing collector retains its 45-second group bound, per-command limits, Pod cap and filtering; log fields, namespace scope and marker allowlist do not expand. Capture errors warn and preserve the observation's original exit status. The caller still enforces the gate. Collection occurs after the observation, so it cannot provide an atomic snapshot of the failed packet or guarantee the failed request appears in bounded logs.

No timeout, retry, quality threshold, traffic route, release policy or acceptance criterion changes. This improves future diagnostic availability; it does not identify or repair the network cause. A later passing run cannot retrospectively resolve the retained failure.

## Verification and reproduction

Four added POSIX test methods execute the actual shell function with owned command stubs. They cover all three blocked stages, all three passing stages, preservation of successful/nonzero observation status when collection fails, and exclusion of the worker-loss scenario. Existing archive replay, later-stage capture and bounded collector tests remain separate.

On an authorized Linux checkout of the candidate revision:

```sh
bash -n rehearsal/kind_network.sh
python -m unittest tests.test_switchback_failure_evidence tests.test_correlation_capture_bounds -v
```

The command stubs are synthetic software checks, not live Kubernetes or model observations. Same-revision Linux CI results must be read from [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19); this preparation document makes no passing-run claim.

Workstation command execution was unavailable during preparation (remote call timed out; native process creation failed). Changes were prepared through GitHub with an expected-head check; local files and running services were not modified. Native tests, real-model quality, GPU capacity/recovery and private staging were not run. Independent label review remains pending and final held-out evaluation stays paused.

A new failure-triggered live capture is demonstrated only if a subsequent isolated rehearsal actually fails at one of these stages and retains its outputs. Keep failures, partial captures and timing uncertainty visible. Staging still requires the [existing environment/access/configuration prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

## Same-source CI result — 22 December 2026

Source `ed0ad088cb7b88286423ed3b793f05bef8b12ea0`; tested PR merge `8c9ec8101755f8ab78d005d7f5dce4f0fb1914ba`.

| Workflow | Unit selection | Overall result |
| --- | --- | --- |
| [Engineering](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50982445465) | 1,169 / 110.079 s / 4 skips; 80% branch-inclusive coverage | Pass, including configured lint/types, browser, documentation links and separate image security job |
| [PostgreSQL fixture](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50982445469) | 1,169 / 104.670 s / 4 skips | Pass; dedicated quota, rollback and evidence-revocation selections each pass 2 tests / 0 skips; restore and owned crash steps pass |
| [CPU rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50982445492) | 1,169 / 77.425 s / 7 skips | **Fail** at the final promotion-traffic gate (exit 1), after Kubernetes execution and both audits pass |

All four added shell methods passed, without skips, in every selection. [Source-bound CI record, commands, exact skips and artifact manifest](../evidence/promotion-route-capture-ci-50982445465.json). Generic-suite PostgreSQL skips do not replace dedicated fixture results; SDK/signing/encryption skips remain explicit.

The CPU log reports 351/352 continuous requests completed, one client timeout and zero wrong completed outputs; 175/176 pairs were correct. The CLI maps exit 1 to a valid blocking decision. Detailed gate JSON, failed request identity/language and its trace have not been extracted or replayed this turn; the timeout is sufficient to violate the unchanged all-requests-complete requirement, but no network cause is established. Do not conflate this with the prior restored-route failure.

Each early preflight/live/restored checkpoint completed and matched 12/12 per language. Thus this run does not demonstrate the new failure-triggered live capture branch. Source execution and its two evidence audits passed; these partial successes do not override the final failed traffic gate.

Separately, single-replica synthetic Pod loss recorded 40 requests: 24 completed, 12 transport/protocol errors and 4 timeouts, with no wrong completed outputs. Loss marker to first correct pair was 6.3469 s and to the full 24-answer gate 8.9146 s. Two-replica loss recorded 66/66 correct completed probes (39 fully within the observed single-ready-endpoint window); two ready endpoints returned at 6.5117 s and the full gate at 8.3355 s. These are distinct CPU fixture scenarios, not model-process restart, private ingress, database or full-service RTO. Latency percentiles, throughput and GPU memory are not reported here.

The [new Kubernetes artifact](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50982445492/artifacts/17514344315) is 842,031 bytes with GitHub-reported SHA-256 `e6524371e93442a7de0cf5c4a6844d7861ef11001868c1e1eeed2fbb1df1c363`; expiry is 29 December 2026. Its upstream manifest is retained, but ZIP bytes have not been copied into Git, independently hashed/CRC-checked or inspected during this access outage. Archive retention and detailed request correlation remain pending. No unchanged CI retry was made.

Overall release stays **blocked**. Prior network failures remain unresolved; real-model comparison and GPU measurements are unchanged. Independent labels remain 0/30 and final held-out evaluation paused. This evidence-only update does not rerun unchanged implementation or waive any gate.


## Derived baseline localization — 22 December 2026

The retained aggregate and exact interval implementation imply that this run's sole incomplete pair ended at or before the promotion-request marker. This is a conditional aggregate-derived phase bound; raw ZIP contents, failed request identity/language and network cause remain unverified. The failed gate remains blocked. See the [derivation, source links and limits](PROMOTION-BASELINE-LOCALIZATION-2026-12-22.md) and [machine-readable checks](../evidence/promotion-baseline-localization-50982445492.json). No CI rerun, inference or runtime change was made for this documentation-only finding.


## Saved caller inspected offline — 23 December 2026

The pinned archive has now passed digest/CRC verification in a separate offline CI audit. The saved failed probe is English holdout-source-01-en, with a caller-side TCP ConnectTimeout before promotion was requested. Replaying the original gate still returns block/exit 1, with only all_requests_complete false. This observation supersedes the earlier archive-inspection limitation without rewriting that historical record. See the [actual caller finding, source/run bindings and remaining limits](RETAINED-TIMEOUT-OBSERVATION-2026-12-23.md) and [sanitized observation](../evidence/retained-timeout-observation-50982445492.json). No server/packet cause or repair is established.


## Bounded filtered-server join — 23 December 2026

A follow-up offline audit scanned four filtered promotion trace files / 11,907 retained rows. The failed probe has no matching server record; all 351 successful caller IDs appear in each server component. No capture warning was reported, but original tail/byte bounds can omit records without warnings. This is bounded absence, not proof of non-receipt, packet loss or a cause. See the [server-join observation and limits](RETAINED-TIMEOUT-SERVER-JOIN-2026-12-23.md) and [permanent sanitized record](../evidence/retained-timeout-server-join-50982445492.json). The original blocking decision and caller observation are preserved.
