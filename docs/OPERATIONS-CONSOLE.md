# GPU operations console

The managed gateway exposes an operator console at `/operations/`. It observes inference traffic, reads the revision catalog, runs release actions, and captures bounded synthetic benchmark reports. The previous CPU dashboard remains at the root of the demo workspace.

## Run the CPU workspace

From a Git checkout, after installing `requirements.txt`:

```bash
python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000
```

Open the root page and choose **Operations console**, or open `/ops/operations/` directly. In a Codespace use the private forwarded port. The workspace runs deterministic fixtures in process and retains state in `.ops-demo.sqlite3`. It is designed for one user in an isolated dev environment. The demo uses non-secret test identities and known answers. Never expose the demo server to a public network.

Try this workflow:

1. Send English and Arabic probes and check the live request total, latency and outcome chart.
2. Validate `regressed`. The Arabic citation failure blocks the release and appears in audit history.
3. Validate `candidate` and promote it. Send another probe and check the revision it reports.
4. Roll back to `stable`.
5. Run benchmarks for two revisions using the same concurrency. Compare them and export their JSON reports.
6. Restart the demo server with the same state path and verify that telemetry, audit history and reports remain available.

Set `PLATFORM_DEMO_OPERATIONS_DB` to a different file to create a separate workspace. The default file and SQLite sidecars are ignored by Git.

## Use the managed gateway

Run the existing managed gateway with the deployment configuration and workload identity from [durable releases](MANAGED-RELEASES.md). Open its `/operations/` page on the private gateway origin. Connect with a release-operator bearer token. The browser retains it only during the page session. The console uses the existing authenticated release APIs, including revision identity checks and generation conflict handling. Enable `enable_synthetic_benchmarks` only in a staging environment with an isolated inactive revision and approved load budget. An inactive configured URL can still share capacity with the active service, so deployment isolation requires operator verification.

| Configuration | Default | Meaning |
| --- | --- | --- |
| `slo_success_percent` | 99.0 | Observed request success-rate target for the selected window |
| `slo_p95_ms` | 2000 | Observed successful completion duration target in milliseconds |
| `enable_synthetic_benchmarks` | false | Enables synthetic benchmark operation against an inactive revision |
| `max_concurrent` | 2 | Gateway concurrency and the maximum allowed synthetic benchmark concurrency |

### Data and operational boundaries

- The console tracks valid authorized inference attempts, including capacity rejection, cancellation and serving failure. Authentication and malformed-request rejections are outside the success-rate denominator. The telemetry contains request IDs, revision, timing and outcome without prompts or completions.
- Gateway timing measures request processing and time to the first nonempty backend delta from the gateway's perspective. Client-observed latency and GPU hardware samples come from [session evidence capture](SESSION-EVIDENCE.md). Report those separately.
- SQLite stores up to 50,000 observations and 250 benchmark reports alongside durable release state. The console labels windows that might be truncated by retention. A small sample supports debugging and can change quickly. The single-gateway design uses the same local-disk and WAL assumptions as the release store. Back up and restore SQLite consistently before operational use.
- A synthetic benchmark uses fixed English and Arabic prompts, a bounded concurrency profile, and a 45-second execution budget. Benchmarks and release operations are serialized. The archive preserves revision identity, run timing, exact-match totals and the profile. It records timed-out and incomplete runs. For GPU utilization, measured cost and a controlled private-versus-managed comparison, use the [session tools and hosting review](HOSTING-COMPARISON.md).
- Keep the console on the protected operator network, use organization-issued workload and operator tokens, and verify TLS, monitoring and retention in staging. Run the [GPU rehearsal](GPU-REHEARSAL.md) for hardware capacity, node recovery and cost evidence.

## API examples

An operator can use the UI or call these routes with an authorized bearer token.

| Method and path | Result |
| --- | --- |
| `GET /internal/operations/overview?minutes=60` | Readiness, active revision, request outcomes, timing and SLO status |
| `POST /internal/operations/benchmarks/candidate-v2?requests=8&concurrency=2` | Execute and persist a bounded synthetic profile when policy allows it |
| `GET /internal/operations/benchmarks` | List retained benchmark reports |
| `GET /internal/operations/benchmarks/{report_id}` | Export one retained report as JSON |
| `GET /internal/releases/history?after=0&limit=50` | Read audited validation, promotion and rollback events |
