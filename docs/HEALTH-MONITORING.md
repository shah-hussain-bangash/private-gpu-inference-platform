# Health transition monitoring

The watcher polls the gateway's liveness endpoint and, while the gateway is live, its readiness endpoint. It writes JSON lines to standard output. The local watcher keeps the confirmed state in memory and emits one event per confirmed state transition.

| Observed condition | State |
| --- | --- |
| Liveness returns a non-200 status or cannot be reached | `gateway_unavailable` |
| Gateway is live and readiness returns HTTP 503 | `upstream_unready` |
| Gateway is live and readiness returns an unexpected status or cannot be reached | `readiness_probe_failed` |
| Liveness and readiness both return HTTP 200 | `healthy` |

By default two consecutive polls of the same unhealthy state trigger an event. Two consecutive healthy polls confirm recovery. Initial healthy polls establish the baseline without a recovery event. A change between unhealthy causes emits another event after the new cause reaches its threshold. Event records contain state, previous state, the number of consecutive polls and a UTC timestamp. They contain no request payloads or tokens. A healthy result is a health-probe observation. The [recovery drill](RECOVERY-DRILL.md) independently verifies a completed inference.

## Rehearse

Run the [one-command loopback rehearsal](LOOPBACK-REHEARSAL.md) to observe the benchmark, serving restart, and health events together. To observe an already running approved rehearsal gateway for a fixed window:

```bash
python3 -m platform_local.health_watch --interval 2 --failures 2 --recoveries 2 --duration 60
```

Use an approved HTTPS origin when observing a remote gateway. Evaluate network routing and service endpoint behavior before attributing failures. A Kubernetes Service can remove an unready endpoint, so a monitor configured against that Service can observe gateway unavailability during a pod-level serving failure.

## Evidence and remaining work

Twenty-eight tests passed. In a local HTTP rehearsal with separate processes, the watcher emitted one upstream-unready event and one recovery event, each after two consecutive polls. The separate recovery observer verified successful inference after restart. Production alert delivery, durable event retention, escalation, and acknowledgement by a named operator still require integration and validation.
