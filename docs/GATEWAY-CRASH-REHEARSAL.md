# Gateway crash and caller-directed standby rehearsal

This check kills only an owned gateway process, preserves its warm peer and model fixtures, and records client-visible failure and subsequent fresh requests. It complements the inference restart and PostgreSQL restore evidence. It does not establish ingress/load-balancer failover, node/zone loss, database failover, GPU recovery or full service recovery.

## Failure and routing policy

Two separately owned Uvicorn gateway processes share a temporary SQLite WAL database locally, or a dedicated empty PostgreSQL fixture database in CI. Both use synthetic model services and disposable identities. No existing workstation gateway, private catalog, credentials or database is reused. Deployment, libpq and telemetry environment settings are filtered out of the owned process environment; the PostgreSQL mode explicitly accepts only the guarded disposable loopback database.

The rehearsal validates/promotes a synthetic candidate through the first gateway. The peer must observe candidate active, stable previous and generation 2. A warmup checks the standby, followed by six primary probes. A deliberately held primary stream must emit a correlated first delta before fault injection.

The caller sends SIGKILL to the owned primary PID, makes one deliberate fresh probe to that now-dead primary, and then selects the already-known standby for subsequent NEW requests. It does not retry that failed probe, replay the partial stream or implement a production client/ingress controller. Twelve subsequent standby probes must complete exactly, including correct routed-revision headers. A new replacement process must read the same persisted release state. Rollback through the survivor must be visible to the replacement and both gateways must serve stable correctly. Rollback clears previous to null and advances generation to 3; it does not make the rejected candidate an automatic rollback destination.

The predeclared local engineering objective is first exact standby response within three seconds of the kill marker. This includes process exit observation, the intentional failed primary probe and the next standby request. It measures explicit caller-directed routing with a known warm standby, not unattended detection or a production SLO. Each startup, request and stream observer has a timeout and the probe counts are fixed.

## Request accounting

A completed run has 27 normal probes: two warmups, six baseline, one dead-primary probe, twelve standby, two replacement and four rollback checks. It also has one deliberately interrupted held stream. All 28 application attempts are accounted for: 26 complete, one fresh probe fails and one stream is interrupted. These are observed losses, not zero-downtime evidence. Completed-only latency quantiles exclude failures and are not a capacity benchmark. Synthetic fixture repeats do not increase independent bilingual quality sample size.

The trace records phase, gateway alias, language, request ID, actual/expected revision, outcome and timing without storing prompts, answers, tokens or private origins. The held stream is accounted separately so its missing completion cannot disappear into aggregate success counts.

## Local measurement — 7 December 2026

[Raw local evidence](../evidence/gateway-fault-local-2026-12-07.json) tested clean source `7d76b79aa39fa200d98ede5035736406e37c4b40`, unchanged during execution. The state backend was temporary same-host SQLite WAL; models were deterministic CPU protocol fixtures.

| Observation | Result |
| --- | --- |
| First deliberate failed primary probe after kill | 0.0035 s |
| First exact standby request after kill | 0.0233 s |
| Declared local three-second objective | Pass |
| Normal probes, including warmups | 26/27 completed and exact; one dead-primary transport failure |
| Held stream | Transport interruption, no completion, no replay |
| All application attempts including held stream | 26/28 completed; two observed losses |
| Completed normal-probe latency | p50 20.102 ms; p95 57.121 ms |
| Standby/replacement before rollback | candidate active, stable previous, generation 2 |
| Replacement after rollback | stable active, previous null, generation 3 |
| Process checkpoints | Standby/model fixtures alive after fault; replacement/standby alive before cleanup |

The [initial failed run](../evidence/gateway-fault-local-initial-failed-2026-12-07.json) is retained. It reached standby/replacement but failed because the rehearsal incorrectly expected previous=candidate after rollback. The existing release store correctly clears that field; the assertion was corrected without changing application behavior or the three-second objective. No failed run was relabelled as a success.

## Reproduce and CI scope

Run on Linux/WSL using the existing locked dependencies from a committed isolated checkout:

```bash
python -m unittest discover -s tests -p test_gateway_failover.py -v
python -m rehearsal.gateway_failover > ../gateway-crash-sqlite.json
```

Four focused unit tests check response revision/request-ID capture, no replay of failed probes, preservation of completion evidence when transport errors occur, failure accounting and isolation from private environment settings. Existing benchmark callers keep their behavior; an optional response-metadata observer supplies evidence without another request.

The CPU workflow runs the same SQLite rehearsal. The enterprise workflow additionally creates its own empty gpuops_gateway_failover database in the existing disposable PostgreSQL container, then invokes `python -m rehearsal.gateway_failover --postgres-fixture`. Its guarded DSN uses verified TLS; it never points at an existing private/shared database. PostgreSQL and CI timings are separate evidence from the workstation SQLite run. Real PostgreSQL results are pending execution at the implementation commit; [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) tracks current checks.

Private ingress identity, health-controller configuration, multi-host shared-state availability, real-model requests, sustained traffic, connection draining/retry semantics and operator acceptance remain staging dependencies. The frozen bilingual candidate, review manifest and held-out run remain unchanged and pending.


## Recorded PostgreSQL CI result — 7 December 2026

[The dedicated CI run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47801158723) passed for pushed code `b266fb15e955a47e5b8d493eb1378bdd5dbd3948` and GitHub merge checkout `527acc17613e223586c072095fd014825ceda69b`. Source remained unchanged during the run. The downloaded ZIP matched GitHub's reported SHA-256; [raw aggregate evidence](../evidence/gateway-fault-postgres-ci-2026-12-07.json) and [provenance](../evidence/gateway-fault-postgres-ci-2026-12-07.provenance.json) are retained beyond artifact expiration.

| Observation | PostgreSQL CI result |
| --- | --- |
| First failed primary probe after kill | 0.0079 s |
| First exact known-standby response after kill | 0.0634 s |
| Three-second engineering objective | Pass |
| All requests including warmups and interrupted stream | 26/28 complete, two observed fault losses |
| Completed-only probe latency | p50 54.39 ms; p95 60.677 ms |
| Interrupted stream | Transport interruption; no completion or replay |
| Replacement release state before rollback | candidate / stable / generation 2 |
| Replacement release state after rollback | stable / null / generation 3 |
| Audit | validate, promote, rollback |

This uses a fresh database in the existing disposable CI PostgreSQL container, not the restore-test source/target databases or a private deployment. After the fault, the standby and both model fixture processes were observed alive. The replacement and standby were alive before owned cleanup; only the injected primary was intentionally killed. SQLite workstation and PostgreSQL CI timings are separate observations on different hardware/configurations, not a matched performance comparison or production failover SLO. Full-service and ingress acceptance remain pending.
