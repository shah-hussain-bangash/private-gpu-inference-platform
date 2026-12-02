# Serving recovery drill

## What the observer verifies

The observer checks gateway liveness, upstream readiness and one completed synthetic inference before announcing the baseline. It waits for the gateway to remain live while upstream readiness reports HTTP 503. Once readiness returns, it requires a completed streamed inference before reporting recovery. Gateway downtime is counted separately. The observer sends health and synthetic inference requests. The operator owns process stop and restart in the disposable rehearsal environment.

## Run the drill

Follow the [GPU rehearsal guide](GPU-REHEARSAL.md) to start the upstream and gateway. Use an operator-approved rehearsal gateway and the same disposable application token.

```bash
python3 -m platform_local.recovery --label single-gpu-serving-restart --timeout 180 --interval 0.5 > recovery-report.json
```

1. Wait for the baseline message on stderr. Stop the serving process using the approved operator procedure while leaving the gateway running.
2. Wait for the upstream-unready message. Restart the approved serving process and model in the same environment.
3. Review the JSON report. The command exits with status 1 when the baseline, outage, or post-outage inference is missing. Record the environment, model and runtime revision alongside the published report.

The interval measures **first observed upstream unready to first successful post-outage inference** using the observer's monotonic clock. Polling, probe duration and time between operator actions affect it. The observer cannot establish the exact failure onset, GPU node replacement time, or availability over a production window. A matching synthetic response is reported separately from inference completion. A hostname other than loopback requires an approved HTTPS gateway origin.

## Local evidence

All 18 automated tests passed. Four new tests covered baseline rejection, upstream failure attribution, readiness without successful inference, and measured recovery. In a separate loopback HTTP drill, the operator stopped and restarted a vLLM-compatible fixture process while the gateway stayed live. The observer captured upstream unready at 0.1081 seconds, readiness restored at 0.4721 seconds, and first successful inference at 0.4843 seconds. The observed interval was **0.3761 seconds**, with zero gateway-unavailable polls. This was a single fixture run. Real model loading and GPU recovery remain unmeasured.
