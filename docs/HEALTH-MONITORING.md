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

## Persist and acknowledge incidents

Use a restricted local directory. The journal is created with owner-only permissions on platforms that honor POSIX file modes. Access to the existing file and parent directory is managed by the local operating system. Use one journal per observed gateway.

```bash
python3 -m platform_local.health_watch --journal "$JOURNAL_PATH" --duration 60
python3 -m platform_local.incident_journal --journal "$JOURNAL_PATH" list
python3 -m platform_local.incident_journal --journal "$JOURNAL_PATH" ack "$EVENT_ID" --operator rehearsal-operator
```

The acknowledgement records the first operator label and timestamp. Repeating the same acknowledgement returns the existing receipt. A different label cannot overwrite it. Replaying the same event ID with identical content keeps one row, while conflicting content is rejected. Recovery records are listed independently. The operator label is locally supplied and has no organization identity enforcement.

## Evidence and remaining work

Thirty-two tests passed. In a local HTTP rehearsal with separate processes, the watcher emitted one upstream-unready event and one recovery event, each after two consecutive polls. The separate recovery observer verified successful inference after restart. The loopback report verified persisted outage and recovery events and a fixture operator acknowledgement after reopening the SQLite file. A separate command-line smoke test verified acknowledgement and readback from different processes. Restarting a watcher resets health transition detection. Production alert delivery, retention policy, escalation, and named operator identity still require integration and validation.
