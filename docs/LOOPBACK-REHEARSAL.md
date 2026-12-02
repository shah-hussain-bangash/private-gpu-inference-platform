# One-command loopback rehearsal

Use this on macOS or Linux with Python 3.11 or newer. The rehearsal starts two Uvicorn processes on ephemeral loopback ports. One serves a deterministic vLLM-compatible fixture and the other runs the actual gateway adapter. It creates a disposable application token, runs sequential and concurrent benchmark profiles, stops and restarts the fixture process, and records whether inference returns. It cleans up the processes it started.

## Run

From the cloned repository, install the dependencies from the [README](../README.md). Then run the rehearsal with no gateway already required:

```bash
REPORT_PATH="$(mktemp)"
python3 -m rehearsal.loopback > "$REPORT_PATH"
cat "$REPORT_PATH"
```

The command records the checkout commit and whether there were local changes. Outside a Git checkout, pass `--revision` with a full Git SHA. That value is marked operator-declared. Keep redirected output outside a clean checkout if you want the report to record clean-checkout provenance.

| Report field | Meaning |
| --- | --- |
| `session` | Eight measured requests per profile, with concurrency 1 and 2. Reports warm-up outcomes, request outcomes, latency, throughput and exact matches to the fixture responses. |
| `recovery` | Baseline, observed upstream unavailability, restored readiness and the first completed post-restart inference. |
| `health_events` | Confirmed outage and recovery events from [health polling](HEALTH-MONITORING.md). |
| `incident_journal` | Reopened SQLite journal containing the outage, fixture operator acknowledgement and recovery. |
| `provenance` | Always `protocol-fixture-no-gpu`. GPU telemetry and declared session cost remain empty. |

A zero exit status requires every measured inference to complete and match its fixture response, recovery to complete with no gateway-unavailable polls, and exactly one upstream-unready event followed by one healthy recovery event, plus a durable fixture acknowledgement in the reopened journal. Fixture timing characterizes this loopback process restart. GPU model load, production availability and cost require the [hardware rehearsal](GPU-REHEARSAL.md).

## Verified run

The automated suite passed 32 tests. A separate end-to-end run completed 16 of 16 measured requests, split evenly between Arabic and English. The gateway remained live while the fixture was restarted and returned a matching post-restart response. The report contained no GPU utilization or cost values.
