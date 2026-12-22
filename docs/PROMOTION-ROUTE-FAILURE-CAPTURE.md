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
