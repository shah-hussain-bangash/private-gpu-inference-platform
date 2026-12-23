# GPU operations console

The managed gateway exposes an operator console at `/operations/`. It observes inference traffic, reads the revision catalog, runs release actions, and captures bounded synthetic benchmark reports. The previous CPU dashboard remains at the root of the demo workspace.

## Run the CPU workspace

From a Git checkout, after installing `requirements.txt`:

```bash
python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000
```

Open the root page and choose **Operations console**, or open `/ops/operations/` directly. The recruiter walkthrough at `/portfolio/` links to operator views and readiness panels. Sign in to reach the selected view. Use **Portfolio walkthrough** in the workspace menu to return. In a Codespace use the private forwarded port. The workspace runs deterministic fixtures in process and retains state in `.ops-demo.sqlite3`. It is designed for one user in an isolated dev environment. The demo uses non-secret test identities and known answers. Never expose the demo server to a public network.

Try this workflow:

1. Send English and Arabic probes and check the live request total, latency and outcome chart.
2. Validate `regressed`. In **Release quality**, select **Blocked** to inspect the Arabic citation score and export the recorded decision.
3. Validate `candidate` and review the routing change before confirming promotion. Send another probe and check the revision it reports.
4. Review and confirm a rollback to `stable`.
5. Run benchmarks for two revisions using the same concurrency. Compare them and export their JSON reports.
6. Restart the demo server with the same state path and verify that telemetry, audit history and reports remain available.

Set `PLATFORM_DEMO_OPERATIONS_DB` to a different file to create a separate workspace. The default file and SQLite sidecars are ignored by Git.

Release Quality reads up to 30 recent validation decisions from the authenticated release history. Older records may have overall language scores only. New records can also show task scores, configured thresholds, failed case IDs, and the dataset checksum. The JSON export contains the selected audit record. Routing reviews capture the current generation so a concurrent release change requires a fresh review.

Choose an earlier validation as a baseline to compare English and Arabic exact-match rates. The available baselines share the selected validation's dataset checksum. The comparison flags changes in the recorded release policy and displays deltas only for groups with complete results and equal case counts.
When both validations completed the same case counts and recorded failed case IDs, **Changes by case** lists new failures, recovered cases, and persistent failures.
Use **Export comparison JSON** to keep both revision and generation references, the dataset checksum, the score deltas, and case IDs in one review artifact.

## Incident response and request diagnostics

Use the **Incident queue** to filter recent incidents by status or search their title and signal. Select an incident to see its severity, acknowledgement, and resolution timeline. Acknowledging an incident removes it from **Needs acknowledgement** while keeping it in the **Open** queue until recovery is recorded.

In **Request diagnostics**, select a result or search for the full request ID to inspect its outcome, serving revision, workload, and timings. **Copy ID** copies only the correlation ID. The results use the time window selected on the overview.

The monitor samples the active revision's actual readiness. It opens or resolves an incident after two consecutive observations agree. It also checks the five-minute success rate and successful gateway p95 against the configured targets once it has enough observations. A missing or incomplete sample does not resolve an existing SLO incident.

In the CPU workspace, choose **Simulate outage**, wait for the readiness incident, then **Acknowledge** and **Restore service**. The drill only changes a deterministic fixture within the demo process. The managed gateway has no synthetic fault route. The incident record preserves the opening, first operator acknowledgement and recovery timestamps in SQLite. The monitor runs while the application is up. External paging and platform-outage monitoring require staging integration.

Request diagnostics lets a release operator inspect the serving revision, outcome, response mode and timings associated with an exact request ID, or filter a bounded list by outcome. Prompts, completions, and bearer tokens are excluded. The incident history retains the latest 250 resolved incidents in addition to open incidents.

## Use the managed gateway

Run the existing managed gateway with the deployment configuration and workload identity from [durable releases](MANAGED-RELEASES.md). Open its `/operations/` page on the private gateway origin. Select **Continue with organization sign-in** when [browser sign-in](ENTERPRISE-STAGING.md#enable-browser-organization-sign-in) is enabled, or use a release-operator bearer token. The browser retains a manually entered token only during the page session. The console uses the existing authenticated release APIs, including revision identity checks and generation conflict handling. Enable `enable_synthetic_benchmarks` only in a staging environment with an isolated inactive revision and approved load budget. An inactive configured URL can still share capacity with the active service, so deployment isolation requires operator verification.

| Configuration | Default | Meaning |
| --- | --- | --- |
| `slo_success_percent` | 99.0 | Observed request success-rate target for the selected window |
| `slo_p95_ms` | 2000 | Observed successful completion duration target in milliseconds |
| `monitoring_interval_seconds` | 20 | Poll interval for readiness and SLO evaluation |
| `enable_synthetic_benchmarks` | false | Enables synthetic benchmark operation against an inactive revision |
| `max_concurrent` | 2 | Gateway concurrency and the maximum allowed synthetic benchmark concurrency |

### Data and operational boundaries

- The console tracks valid authorized inference attempts, including capacity rejection, cancellation and serving failure. Authentication and malformed-request rejections are outside the success-rate denominator. The telemetry contains request IDs, revision, timing and outcome without prompts or completions.
- Gateway timing measures request processing and time to the first nonempty backend delta from the gateway's perspective. Client-observed latency and GPU hardware samples come from [session evidence capture](SESSION-EVIDENCE.md). Report those separately.
- SQLite stores up to 50,000 observations and 250 benchmark reports alongside durable release state. The console labels windows that might be truncated by retention. A small sample supports debugging and can change quickly. The single-gateway design uses the same local-disk and WAL assumptions as the release store. Back up and restore SQLite consistently before operational use.
- A synthetic benchmark uses fixed English and Arabic prompts, a bounded concurrency profile, and a 45-second execution budget. Benchmarks and release operations are serialized. The archive preserves revision identity, run timing, exact-match totals and the profile. It records timed-out and incomplete runs. For GPU utilization, measured cost and a controlled private-versus-managed comparison, use the [session tools and hosting review](HOSTING-COMPARISON.md).
- Keep the console on the protected operator network, use organization-issued workload and operator tokens, and verify TLS, monitoring and retention in staging. Run the [GPU rehearsal](GPU-REHEARSAL.md) for hardware capacity, node recovery and cost evidence.

## Shift handover

Select **Export handover** in the Operations Console. The JSON snapshot includes the current Git revision, active and previous routes, readiness, telemetry for the selected window, recent incidents, and references to recent release actions, benchmarks, and the current-revision production review. Only a release operator can export it. Treat the result as operational evidence. Store it in the approved team workspace alongside the relevant change or incident record.

## Production readiness

Open **GPU evidence** for the archived RTX 3080 workstation run. Compare load profiles, select a bilingual dataset and prompt run, and download the archive. The evidence view displays the source revision, restart observation and quality decision. Use **Production readiness** for evidence specific to the deployed environment.

Open **Launch review** to see the next incomplete gate, the deployed revision, and configured gateway connections. Connection indicators describe the gateway configuration. Use the evidence checklist to record successful tests of those connections.

The [production-readiness workflow](PRODUCTION-READINESS.md) covers GPU serving evidence, recovery and attributable cost, and staging controls. The console archives a review for the current revision and keeps operator attestations separate from measured checks.

## API examples

An operator can use the UI or call these routes with an authorized bearer token.

| Method and path | Result |
| --- | --- |
| `GET /internal/operations/overview?minutes=60` | Readiness, active revision, request outcomes, timing and SLO status |
| `GET /internal/operations/handover?minutes=60` | Download an operator handover snapshot as JSON |
| `GET /internal/operations/production-review` | Read the current production-readiness checklist and latest archived review |
| `POST /internal/operations/production-review` | Archive an operator-submitted review bound to the deployed Git revision |
| `POST /internal/operations/benchmarks/candidate-v2?requests=8&concurrency=2` | Execute and persist a bounded synthetic profile when policy allows it |
| `GET /internal/operations/benchmarks` | List retained benchmark reports |
| `GET /internal/operations/benchmarks/{report_id}` | Export one retained report as JSON |
| `GET /internal/releases/history?after=0&limit=50` | Read audited validation, promotion and rollback events |
| `GET /internal/operations/requests?minutes=60&outcome=backend_failure` | Fetch recent payload-free request diagnostics |
| `GET /internal/operations/incidents` | Read open and recently resolved incidents |
| `POST /internal/operations/incidents/{incident_id}/acknowledge` | Record first operator acknowledgement |


### Staging evidence checklist

Open **Production readiness** to record real GPU serving, canary and failover, NAWA and on-call integrations, restore and security, and actual operating cost. Select a check, enter the deployment name on the first edit, and save the result and evidence summary. Measured results require the SHA-256 of the source report. Network isolation and on-call receipt use operator attestations.

The dashboard groups evidence for the deployed Git revision and shows each area as pending, failed, or recorded. A recorded badge reflects the submitted evidence. The Codespace dashboard identifies itself as a CPU demo workspace. Run the [enterprise staging checklist](ENTERPRISE-STAGING.md) on the approved infrastructure to collect measured results. Existing JSON readiness reports can still be imported.

### Report intake, GPU fleet, and history

- **Import staging source reports** maps GPU session and bilingual quality, canary drill, deployed NAWA verification, PostgreSQL restore, and matched billing JSON to their checklist entries. The server validates report structure and revision or deployment identifiers when supplied. It stores a normalized source hash and a summary. Collector-supplied data remains subject to operator review.
- **Live GPU fleet** reads authorized Prometheus instant queries for the `private-inference-dcgm` job. Set `PLATFORM_GPU_PROMETHEUS_ORIGIN` to an approved HTTPS origin and `PLATFORM_GPU_PROMETHEUS_TOKEN` to a dedicated read credential. Keep egress restricted to that collector. The server supports legacy DCGM percent and MiB fields and the newer ratio and byte fields. GPU sample ages above two minutes are marked stale. The CPU workspace displays its demo state before any real GPU source is present.
- **Review history and comparison** shows up to 50 retained snapshots, with deployment and Git revision filters. Select two snapshots to compare recorded results, including changes to status, summary, or source hash.

Publish the same artifacts from an approved scheduled job using `python -m rehearsal.publish_evidence --origin "$PRIVATE_GATEWAY_ORIGIN" --revision "$DEPLOYED_REVISION" --deployment gpu-staging --kind cost cost-report.json`. Provide the dedicated release credential through `LOCAL_RELEASE_TOKEN`. The CLI reuses the dashboard's validation and prevents concurrent edits from being overwritten.

For **canary**, supply the controlled recovery-probe report with separately recorded `canary_percent` (5), `canary_start_generation`, `canary_stop_generation`, and `target_seconds`. For **restore**, supply the PostgreSQL restore report plus the measured `lost_commits`, the accepted `max_lost_commits`, and `target_seconds`. Use `--metadata` to add these fields from a separate, reviewed JSON file when publishing through the CLI.


### Launch review and fleet triage

Production readiness has dedicated views for the evidence checklist, GPU fleet, reports and history, and launch review. Use the fleet search and sample filters to triage fresh or stale devices. The high-load filter uses fresh utilization at 90% or higher or framebuffer use at 95% or higher.

The launch review summarizes the five staging evidence areas and the archived operational sign-off for the current revision. Download the staging handover to share those checks and the current review through the approved workflow. Demo evidence is labeled in the export and does not satisfy production readiness. In historical comparisons, enable **Changed checks only** to focus on changes in status, summary, or source hash.

### GPU Operations sign-in

The console opens with a workspace access screen. The overview places inference traffic beside incident and staging status, with serving revisions below. On a managed gateway, enter an organization-issued release-operator token. The gateway verifies the release role before the browser opens the console. The browser keeps the credential in the tab. Signing out clears the tab's credential and reloads the locked console. Token issuance and revocation remain with the configured identity provider.

In the private CPU Codespace, use the sample username `demo` and password `gpu-demo`, or select **Use demo credentials** to fill the form. These sample values run the demo sign-in flow. GitHub manages access to the private Codespace. Direct links to demo views open the requested view after sign-in. Select **Return to sign-in** in the workspace menu to reset the demo sign-in state.


### Overview interactions

The **Operator attention** card prioritizes an unavailable active endpoint, open incidents, missed service targets, and open staging evidence. Follow its action to the relevant view. The card calls out unavailable telemetry when a refresh fails.

On a narrow screen, select **Navigate** to open the grouped workspace menu. On the overview, select a bar or time bucket to see completed and unsuccessful requests for that interval. With the chart focused, use the arrow keys, Home, or End to move between buckets. The overview displays current telemetry status and target details beside the headline metrics.


## Model selection, budgets and permissions

The header identifies the selected public model. Multi-model gateways list only deployments accessible to the current operator. Switching changes the model's operational workspace, release state, budget history and review queue while keeping the access token in this tab on the same origin. A single-model gateway lists its one configured model. Unsaved budget and review drafts must be finished or cleared before switching.

Open **Models & budgets** for context/output/concurrency settings, rolling token-consumption meters, model permissions, your granted actions and an explicit inference-feature matrix. Tool calling, images/audio, embeddings and asynchronous batches remain marked **Not implemented**.

Budget changes are authenticated operations mutations. Changes persist in the release database, use optimistic versions and record operator, reason and timestamp. Roll every gateway replica to this version before enabling dashboard overrides; older binaries do not enforce them. Runtime caps cannot exceed the original approved workload ceilings; signed configuration remains the source of those ceilings. A changed base policy invalidates an old override. Minute and 24-hour usage includes active reservations and settled usage. Unknown usage is not estimated. Standalone counters reset on restart; PostgreSQL counters and reservations survive gateway restarts. Local accounting retains at most 50,000 request records per workload over 24 hours and rejects further admissions until capacity becomes available. CPU demo quantities are explicitly synthetic fixture units, not real-model token measurements.

Controls for operations mutations, validation and promotion follow the session's verified permissions. Read-only users can inspect data but do not see mutation buttons. The server independently checks every action. These controls do not modify identity-provider credentials or grant permissions.

## Evidence-backed document review

**Document review** provides pending/accepted/rejected filters, canonical claim fields, source facts, a supporting-source selector and a required decision note. Accepting requires the server to verify the selected source against the exact record, field and value without unresolved conflicts. Rejection returns the claim for correction. Decisions record the actor and time and cannot be overwritten by a stale review.

The CPU workspace seeds ten explicitly synthetic English/Arabic review cases. Managed deployments do not receive fixture cases. An application adapter can supply up to 250 trusted, versioned cases through `build_managed_gateway(document_review_cases=...)`. A case includes `id`, `language`, `claim` (`record_id`, `field`, `value`), `evidence` (source IDs and independent canonical facts), `source_reference`, `provenance` and `reason`. The decision endpoint never accepts replacement facts from the operator form. Reusing an ID with changed evidence is rejected; use a new versioned ID. Do not supply model-authored or unreviewed facts as trusted evidence. Queue records persist source facts: apply the application's approved data access and retention policy before connecting real documents. This workflow does not measure extraction from unstructured source documents.

## Latest local measurements

**GPU evidence → Latest local validation** shows the 7 December 2026 real RTX 3080 session separately from the deterministic fixture results and the older workstation archive. The real-model document challenge remains 8/9 English and 5/9 Arabic; promotion stays blocked. A report download preserves its source hashes, provenance and tested Git revision. The view identifies when that revision differs from the deployed code. One local vLLM restart and short synthetic probes do not complete production availability or staging acceptance. The existing production-readiness views retain the pending organization identity, paging, PostgreSQL restore, infrastructure failover and operational sign-off checks.


Dashboard bilingual report imports now require explicit operator language criteria and preserve exact decimal text through the API and policy-bound compiler. Optional category floors remain explicit. Imports are advisory and do not grant promotion authority or final held-out acceptance. See [dashboard criteria and verification](DASHBOARD-QUALITY-CRITERIA.md).


[Development phases in the dashboard and portal](DEVELOPMENT-PHASES-UI.md) share a read-only seven-phase catalog, recorded review metadata and evidence/prerequisite links. The protected console API retains reader authorization; public demo data excludes private reviewer fields. Planning status does not approve labels, start workloads or authorize release.


[Approval ownership in operations and handover](APPROVAL-POLICY-VISIBILITY.md) now uses the running gateway assessment alongside persisted state. Foreign/inherited/unavailable ownership holds relevant controls and labels stored canaries accurately; default persistent limitations and all server gates remain. No policy was enabled or distributed durability/production acceptance claimed.
