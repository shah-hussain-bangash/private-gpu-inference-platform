# Security and operations

[Backup receipt handling](BACKUP-PUBLICATION-PORTABILITY.md#receipt-contract): require the durability/permission capabilities appropriate to the approved environment. Windows functional copy success does not satisfy confirmed directory-sync or ACL requirements. CLI exit 3 means a snapshot was published with directory sync unconfirmed; inspect it before retrying. Other failures also require destination inspection, not blind overwrite.

[Pending evidence checks](DURABLE-EVIDENCE-CHECKS.md#operator-handling) hold candidate use and expose protected status flags. Preserve the intent and operation history; repair persistence and use audited canary stop/fresh validation when required. Do not hand-edit a hold or blindly retry an operation with unknown commit outcome. Wider Windows backup fsync and symlink-control errors remain documented, separate from Linux CI.

For [basic gateway readiness](READINESS-PROBE-FAILURES.md#basic-gateway-readiness--21-december-2026), a non-boolean callback result is an integration fault and returns 503. Correct the probe contract; do not coerce a dictionary/string into readiness. A boolean-true declaration is not model-quality, loaded-artifact or GPU-capacity acceptance.

For a stalled response consumer, the [stream delivery deadline](STREAM-DELIVERY-DEADLINE.md) closes cooperative response work and releases the owned gateway slot. Missing terminal delivery remains incomplete/unknown; do not automatically replay it. A completed inference metric does not prove receipt. Preserve request correlation and follow the separate worker/service incident runbook.

[Upstream stream contract and reproduction](UPSTREAM-STREAM-CONTRACT.md#reproduce): validate actual worker framing/served alias and one aggregate usage before rollout. Repeated/continuous non-null usage now fails the text-completion contract. Treat partial SSE followed by error as failed, even if HTTP headers were 200. No timeout, retry, generation setting or existing service was changed.

[Process approval procedure](PROCESS-OWNED-APPROVALS.md#reproduce-and-configure-later) intentionally requires fresh approval after every gateway reconstruction. Use one active local instance, rebuild through the process factory, and review owner-only pause fields separately from desired canary state. Do not enable behind load-balanced/preloaded workers or bypass ownership to resume. No live catalog was changed.

[Local fence configuration and recovery limits](LOCAL-EVIDENCE-FENCE.md#reproduce-and-configure-later): explicitly initialize a new private journal and bind its actual SQLite state path only for an authorized future configuration. Never reset/move journals to bypass holds. Missing journals block new startup; fresh validation after primary repair may advance eligibility. Both-write failure remains a restart gap; no existing deployment was changed.

[Network diagnostic procedure](NETWORK-COUNTER-DIAGNOSTICS.md#reproduce) captures only fixed read-only proc fields in the owned disposable admission rehearsal. Preserve before/after/final records with existing traces on failure and review missing/noncomparable statuses. Intentional denied probes share the counters, so increases do not establish the historical timeout cause. No existing service or policy was changed.

[Offline manifest workflow](OFFLINE-WORKER-MANIFEST.md#reproduce-without-model-startup) uses an immutable staging copy and existing reviewed model/image references, then an authorized private catalog reference. Capture identity from the CLI stderr; do not copy synthetic pins or assume prompt/runtime execution was verified. A captured manifest changes only on approved gateway reconstruction; no existing settings or services were changed.

[Worker identity configuration and checks](WORKER-IDENTITY-CONSISTENCY.md) are opt-in per revision. Use an actual reviewed manifest digest, cover every required active/candidate/rollback target and verify its producer against loaded artifacts/profile before intended deployment. Missing or changed declarations refuse responses; no automatic active rollback or acceptance follows. No live catalog or credential was edited.

[Frozen admission](FROZEN-RELEASE-ADMISSION.md) requires an explicit mode and per-candidate report/review/serving mapping. Missing requirements/review/suite block validation, promotion and canary without evaluation. The managed factory can require this mode via PLATFORM_REQUIRE_FROZEN_ADMISSION=1; no existing environment/catalog was changed. Use only actual reviewed evidence in a later authorized configuration. Rollback remains available; successful revocation persists, but failed audit persistence still requires reconciliation before restart/replica reuse.

[Release evidence freshness](RELEASE-EVIDENCE-BINDING.md) changes the policy fingerprint: old approvals require fresh validation under current pinned inputs. Observed drift creates an evidence_invalidated event and clears approval/canary; source restoration does not restore a committed revocation. Failed audit persistence requires manual reconciliation before restart/replica reuse; the local hold is not durable/shared. Existing state schemas/settings were not migrated or changed here. Rollback remains available subject to its existing checks.

The [synthetic journey rehearsal](SYNTHETIC-DOCUMENT-JOURNEY.md) uses only new outside-checkout private files and in-process clients. Retain pending/uncertain requests for manual reconciliation; same-ID retries never resubmit inference. Audit-write failure rolls back a review decision. Policy/source/revision changes block stale review. Its default demo deletes only its own temporary namespace; an explicit retained run requires a new private directory. Do not point it at existing databases or expose fixture identities as a live service.

The [known-task API](KNOWN-TASK-CONTRACT.md) is opt-in per verified workload: `allowed_tasks` grants explicit tasks and `require_task_contract` also blocks raw chat for that subject. Default task-disabled budgets retain their prior override fingerprints. Change only reviewed/signed catalogs in an authorized deployment; existing local/private settings were not changed here. Retain request/revision/task/language/contract response headers in approved application evidence. A contract-policy change invalidates prior approval, but legacy model validation does not accept new task-prompt quality; successful task responses remain marked unaccepted.

The [CPU-only external watchdog/WSL bridge](EXTERNAL-WATCHDOG-BRIDGE.md) adds a caller-pinned owned observer, same-snapshot physical/commit checks, bounded strict private RPC, cooperative helper lease and conservative cleanup/overlap receipts. The native cross-OS preflight remains **failed at preparation**, with confirmed cleanup and no workload release. The [fixed descendant scenario](CPU-DESCENDANT-SCENARIO.md) is now implemented and locally checked; actual delegated containment/abort and model startup acceptance remain pending.

The [owned workload containment primitive](WORKLOAD-CONTAINMENT.md) adds paused new-child handshakes, scoped process cleanup, outside-checkout persistent claims and wait/empty-scope receipts. Twenty tests separate simulated cgroup files from two native CPU handshakes; the native read-only WSL delegation check refused startup before any write. External host watchdog/bridge, actual delegated containment and real-model supervision remain pending. [Bounded experiment proposal](BOUNDED-STARTUP-EXPERIMENT.md); no execution authorization follows.

The [PostgreSQL audit-fault observation](POSTGRES-ROLLBACK-AUDIT-FAULT.md#retained-observation--12-december-2026) is now retained as exact Git-tracked ZIP/JSONL bytes plus source/run provenance. The 12 December dedicated command passed two tests without skips on PostgreSQL 16.16 over TLS. Offline byte/aggregate replay adds no database run, real-model score, service-recovery measurement or acceptance result.

The [dedicated PostgreSQL rollback audit-fault fixture](POSTGRES-ROLLBACK-AUDIT-FAULT.md) adds a separate new loopback CI database, guarded target/empty-schema checks and the actual adapter exception/reopen/retry sequence. Generic full-suite jobs skip this integration; the dedicated CI step must execute it separately. No local database or runtime behavior changes, real-model rollback or service-recovery acceptance follow.

The [rollback audit-write fault control](ROLLBACK-AUDIT-ATOMICITY.md) verifies that a rejected rollback event preserves active/previous revisions, approval, live canary, generation and history across reopening. Removing the owned synthetic fault permits exactly one persisted rollback to the intended previous revision; stale retries remain blocked. Existing behavior passes without runtime changes. This is disposable SQLite evidence, not PostgreSQL fault injection or service recovery.

The [12 December connection-failure analysis](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md) retains a CPU Kubernetes run with 85/86 completed requests and 42/43 correct pairs. One Arabic TCP connection timed out; route/Pod snapshots stayed unchanged and the checkpoint remained complete. The unchanged continuity assertion correctly failed. No timeout repair, language-specific cause, real-model result or staging acceptance is established.

The [dataset boundary checks](BILINGUAL-ERROR-ANALYSIS.md#strict-dataset-decoding-before-scoring--12-december) reject ambiguous/non-finite JSON and invalid field shapes before evaluation requests. Preserve the rejected input and correct its author/exporter; do not silently choose duplicate values or replace non-finite metadata. Valid byte hashes and literal answer strings remain unchanged. Run the six synthetic controls with `python -m unittest discover -s tests -p test_dataset_boundary.py -v`; they are not model or held-out acceptance.

Use `python -m rehearsal.quality_routing` for the [fixed exposed task-routing diagnostic](BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december). Exit 0 means analysis completed, including the retained 3/8 selected stress matches per language; invalid inputs exit 2 without result JSON. No model/network call, fresh held-out input or release-state mutation occurs. Do not use cue matches as promotion evidence or tune the pending corpus to them.

The [CPU fixture owner](WINDOWS-HOST-MONITOR.md#owned-timer-cleanup-fixtures--12-december) requires a fresh outside-checkout log and new owner per attempt. Check cleanup status/wait receipt rather than child disappearance alone. On uncertain wait/signal/closure, retain the owner; an explicit stop may retry that same handle, while uncertain creation blocks another start on that instance. Never replace this with PID discovery/termination or apply its demo policy to existing services/models. Native success and simulated failure evidence are labelled separately.

The [v2 freshness check](WINDOWS-HOST-MONITOR.md#live-freshness-signal--12-december-2026) must receive identity/policy expectations and liveness from the caller's owned handle. Missing/partial/terminal/error, stale/future clock, exhausted budget, source/run/floor mismatch or unknown observer state holds. The positive signal is observation-only and point-in-time. Do not adopt the fixture's short age bound or demonstration floor as model policy, or use historical v1 logs as live permission. Only a separately owned coordinator may act on its own disposable fixtures; real-model abort acceptance is pending.

The [Windows memory journal](WINDOWS-HOST-MONITOR.md) provides a bounded, observation-only native Windows command with fresh external log paths and an explicit observation floor. Exit 0 records samples; exit 1 records a floor breach; neither authorises a workload. Missing terminal/torn tail remains incomplete. Floors in the retained tests are demonstration/synthetic inputs, not a validated GPU budget. The monitor stops only itself and never signals a model, WSL, dashboard or existing service. Avoid another GPU trial until the remaining budget/supervisor integration is accepted.

The [host-event investigation](WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up) found 99.79% system commit usage shortly before interruption, with no confirmed restart trigger. Before another GPU startup, define and validate host-memory admission/abort and monitoring outside WSL; GPU headroom alone is insufficient. Do not infer safe capacity from later snapshots or change pagefiles/WSL limits, logging, drivers or other applications automatically. The collector itself performs retrospective reads only.

After the [unexplained WSL interruption](WORKSTATION-INTERRUPTION-2026-12-11.md), GPU startup retries are pending read-only workstation investigation. Preserve stale checkpoints/log hashes rather than fabricating cleanup or readiness. The existing CPU dashboard was manually restored from its unchanged checkout/database after retaining a private copy; release tables matched. This supplies no RTO, automatic failover, database restoration or full-service recovery result. Do not reset WSL/GPU, replace the runtime or lower frozen settings to obtain a pass.

The [conditional-profile follow-up](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md#conditional-profile-follow-up) binds the inspected allocator-source hash, queries RDMA/FABRIC attributes and recomputes granularity for the selected no-export profile. Capability uncertainty/FABRIC support stops allocation. It retains the 2 MiB cap, supervisor headroom/deadline and owned-child boundaries. Both attributes were false; another unchanged cold-granule retry cannot diagnose the model-startup OOM.

The [one-granule CUDA create/release control](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) allocates at most 2 MiB in an owned fresh process, without model, mapping or reset calls. Its supervisor supplies a free-memory admission check and subprocess deadline; the worker alone does not. Success is not worker readiness. Preserve release/time-out failures as unconfirmed, use distinct private attempt paths and never retry/reset or alter frozen serving settings merely for a pass.

For [paired error analysis](BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary), exit 0 means valid diagnostic output even when regressions exist; it never authorizes release. Ambiguous/non-finite report JSON or an input error returns exit 2 with no diagnostic JSON and a sanitised message. Preserve malformed originals and correct their exporter; do not normalise away conflicting keys to make evidence appear valid.

Use the [acceptance handoff](ACCEPTANCE-HANDOFF.md) for the next local/staging dependencies. Its environment fields are existing configuration/delivery references, not a provisioning or deployment request. Keep the actual held-out run pending until independent review and explicit authorization to resume; generic console smoke examples do not satisfy the frozen gate.

The [report destination guard](FINAL-QUALITY-PROVENANCE.md#report-storage-parent-and-symlink-boundary) checks the actual parent directory as well as the resolved destination. An in-checkout file symlink pointing outside is refused because atomic replacement would replace the symlink inside the checkout. Use fresh private external paths; the guard neither reserves filenames nor protects against concurrent directory/symlink changes. A parent-directory alias is permitted only when actual storage and destination are outside.

The [CUDA capability probe](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#query-only-cuda-capability-observation) queries support/granularity in a fresh process without model startup or allocation APIs. Run it under a subprocess deadline with fresh report paths; the archived supervisor is workstation-bound. A completed query cannot establish allocatable capacity or resolve the earlier OOM. Never use its exit 0 as promotion or startup acceptance, and do not change frozen settings based solely on it.

For a later authorised final run, [inspect checkpoint phases](FINAL-QUALITY-PROVENANCE.md#completed-evaluation-progress-checkpoints): `in-progress` retains completed variant/corpus runs but is blocked, with no claim that later cleanup/finalization succeeded. A failed progress write stops later evaluation; a failed final write can leave earlier progress. Preserve that file and use a fresh attempt path rather than resuming/replaying requests automatically. Actual final held-out execution remains pending review.

For the [direct quality compilers](FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries), distinguish exit 2 (invalid/unreadable input, no decision JSON) from exit 1 (valid evidence blocked). Duplicate keys and non-finite metadata are invalid. Preserve the original source and correct its exporter rather than normalising ambiguous input into an accepted report. Post-argument errors omit private paths; retain detailed exporter diagnostics privately. Held-out review and release criteria remain unchanged.

Run [exposed shortcut analysis](BILINGUAL-ERROR-ANALYSIS.md#prompt-only-shortcuts-on-exposed-data--11-december) offline when reviewing dataset coverage. Interpret required abstentions together with answerable controls, and keep deterministic shortcut predictions separate from model scores. Exit 0 is diagnostic completion, not promotion eligibility. The existing fresh held-out review/run remain pending and unchanged.

Use [offline startup inspection](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#offline-allocation-path-inspection) to retain a bounded log digest/current-runtime source fingerprint before considering a new diagnostic capacity window. It never imports GPU packages, retries a worker or changes installed sources. Matching traceback/current-source lines narrow an operation; they do not establish the allocation cause or sufficient capacity. Keep raw logs private and use fresh report paths.

The [latest owned GPU startup failed before readiness](WORKSTATION-STARTUP-FAILURE-2026-12-11.md) despite passing nominal preflight headroom. Treat that check as admission information, not reserved allocator capacity. Preserve the failed attempt; use an approved capacity/diagnostic window and a separately versioned baseline if settings change. No reset, existing-process termination or memory-fraction change was used to obtain a pass.

After a fatal monitor failure, [later profiles are refused at the next profile boundary](GPU-TELEMETRY-LIFECYCLE.md#profile-boundary-failure-handling). A completed profile checkpoint can remain in a failed run; it is not complete-session acceptance. An in-flight profile is allowed to finish under its existing limits. The session tool preserves the original benchmark failure/cancellation while consuming monitor failure; fresh cancellation during cleanup still propagates.

Treat [unconfirmed telemetry cleanup](GPU-TELEMETRY-LIFECYCLE.md) as fatal, not an ordinary dropped sample. New queries are blocked while retained state exists; retry only those retained handles on the original live event loop. A closed loop/host loss needs operator investigation. Do not clear the registry or signal guessed PIDs to bypass confirmation. These helper states are separate from model/gateway/database recovery.

The serving runner now [rejects ambiguous GPU discovery](SERVING-SOURCE-PREFLIGHT.md#post-start-gpu-discovery) and uses the helper deadline off the event loop. Discovery failure is retained after worker startup and before requests; the owned-worker stop path is invoked. Do not infer worker placement or full cleanup from a visible UUID. Multi-GPU/MIG acceptance and real-driver validation of the [telemetry cleanup guard](GPU-TELEMETRY-LIFECYCLE.md) remain open.

Pre-start development/serving GPU metadata and serving runtime-version queries now have [15-second helper timeouts](SERVING-SOURCE-PREFLIGHT.md#bounded-pre-start-metadata). If one times out, inspect the retained phase/type and checkpoint; no model was constructed. Keep the failed attempt and use a new report name for retry. This does not bound post-start monitoring, full-run cleanup or actual inference recovery.

Use the [offline workstation audit](WORKSTATION-EVIDENCE-AUDIT.md) to verify the curated retained bundle before interpreting its release ledger. Exit 1 is the expected verified/blocked outcome; exit 2 means invalid evidence. It writes no release state. After legitimate review/compiler changes, version the evidence and audit deliberately; do not revert approval or weaken criteria to recreate a green historical audit.

For final quality evidence, require the [complete finalization envelope](FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency), not just a top-level completed status. Failed/pending phases, stale active work or missing/malformed failure collections block the execution gate. Preserve dated decisions when replay rules change and retain the new gate delta separately. A passing metadata check does not verify OS resource cleanup or full-service recovery.

Keep the canonical frozen corpus available when running evaluation. The [dataset identity guard](FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) also recognises copied held-out files: identical bytes still require review, while changed bytes retaining the same identity are rejected before requests. Do not treat a renamed or reformatted file as reviewed evidence. Final held-out review and inference remain pending.

## Environment progression

| Environment | Access, data and operational intent |
| --- | --- |
| Local | Local test backend and synthetic fixtures for contracts and release logic |
| GPU rehearsal | Short-lived authorized environment, restricted access and a synthetic benchmark |
| Hosted staging | Intended identity and network configuration, synthetic data, real alerts and rehearsed operational handover |
| Production | Approved workload and environment, named service owner, monitored rollout and signed acceptance |

## Security controls and verification

- Authenticate workloads and separate application, release and operations roles. Issue short-lived credentials through the target identity provider. Keep keys outside configuration and evidence.
- Restrict access to the serving plane, validate TLS, deny unnecessary egress, and grant least-privilege access to the model registry and telemetry. Verify these controls in the selected environment.
- Verify artifact integrity and model licensing before import. Review dependency and image findings and record remediation or an approved exception before release.
- Cap request size, queued requests, concurrent work and generated tokens. When capacity is exhausted, reject excess requests without creating an unbounded backlog.
- Record identity reference, outcome, request ID and revision without collecting prompts or completions in default observability. Validate log scrubbing with synthetic markers.
- Document data classification, approved processing boundaries and data retention with the responsible organization before real workloads enter the system.

## Monitoring and incident response

The [local health watcher](HEALTH-MONITORING.md) emits outage and recovery transitions as JSON lines and can persist them with local operator acknowledgements in an SQLite journal.

Measure end-to-end availability, accepted-request success, p95 time to first token, p95 total latency, queue age, token throughput, active revision, GPU utilization, GPU memory pressure and test spend. Separate rejected, timed-out, cancelled and completed requests. Track telemetry freshness. Alert the designated owner when the agreed service threshold is breached. Preserve the baseline measurements and alert acknowledgement as evidence.

| Incident | Operator response | Recovery evidence |
| --- | --- | --- |
| Candidate regression | Stop candidate traffic, restore the accepted revision, verify health and run bilingual smoke checks | Release IDs, traffic change, elapsed time and post-rollback metrics |
| Serving process exits | Observe readiness changing, restart or reschedule the service, then prove successful inference after reload | Timeline from failure to measured service return |
| GPU node lost | Activate replacement or standby capacity if approved. Pause admissions if usable capacity is unavailable | Observed recovery or documented unmet objective and action |
| Saturation or unreliable telemetry | Apply admission limits, inspect queue and GPU health, and freeze promotion while evidence is incomplete | Bounded errors, restored monitoring and alert receipt |
| Suspected data exposure | Pause affected traffic, restrict access, preserve approved audit evidence and notify the responsible security owner | Incident timeline and approved closure actions |

Stateless inference recovery relies on restoring configuration, approved model artifacts and credentials. Back up and test restore of the release manifests, deployment configuration and required operational records. Production SLOs, availability design, recovery time and data recovery objectives require owner agreement and observed validation.

## Cost boundary

Develop locally first. Budget one short GPU rehearsal and prepare images, fixtures and evidence collection in advance. Record provisioned duration, rates and attached-resource costs. Agree who shuts the environment down and when. If using an Azure VM, verify the deallocated state and separately check billable retained disks and related resources. Ongoing production capacity requires its own approved cost model.

Reference · [Azure VM billing states](https://learn.microsoft.com/azure/virtual-machines/states-billing)

For enrolled workload quotas, a dedicated metrics identity, and durable notification delivery, see [enterprise operations](ENTERPRISE-OPERATIONS.md).

## Bounded local workstation run

Use `python -m rehearsal.development_review --check` to compare the [generated development packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md) with its current source. Exit 0 means matching unreviewed text, 1 means text drift, 2 means invalid/unreadable input. Keep real reviewer feedback in a separate versioned record; a generation check does not judge that feedback or approve labels. The original held-out run remains pending.

The [development stress pack](BILINGUAL-DEVELOPMENT-STRESS.md) supports offline coverage checks only at present: `python -m rehearsal.development_coverage`. Review its author-labelled prompts/answers/rationales and version legitimate corrections before later model use. A later trial needs its own development plan and viable supervised hardware; existing GPU startup/final held-out dependencies remain open.

Follow [the measured runbook](QUALITY-EXPERIMENT-2026-12-07.md#reproduce) in a committed isolated checkout. Confirm free GPU memory without stopping other applications. Use cached approved weights, separate temporary loopback processes/tokens and output/cache outside source. WSL Unix IPC paths must be short: sockets use `/tmp`; long workspace paths exceeded the limit during development. Never restart an existing gateway/model using these commands.

Observed 25.6624/26.1293-second windows measure first model-unready to completed exact English inference with gateway alive. They exclude gateway failover, database restore, node/zone loss and full service recovery. Polling is 0.5 s and the 60 s target is a local engineering objective. Both restarts logged a semaphore cleanup warning at exit; investigate sustained runtime cleanup before acceptance.

Retain failed prompts and the old Arabic abstention regression. Keep independent label review/final evaluation pending until actually reviewed. Any tuning after final responses needs a new untouched evaluation cycle. [Staging dependencies](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

## PostgreSQL restore evidence

The [bounded restore integrity rehearsal](POSTGRES-RESTORE-REHEARSAL.md) compares public-table contents and sequence state, refuses unsafe targets and reports failure phases. It requires a quiescent source and an empty isolated target. Matching source checkpoints do not prove no intervening writes. Database restoration, gateway failover and full service recovery remain separate acceptance checks; aggregate CI evidence is a synthetic rehearsal, not private staging acceptance.

## Gateway crash evidence

The [gateway crash rehearsal](GATEWAY-CRASH-REHEARSAL.md) measures a killed owned process, an interrupted stream and explicit caller selection of a known warm peer. It preserves all failed attempts, never replays the stream, and checks shared release state, replacement startup and rollback. This is distinct from inference restart, database restore, production ingress failover and full service recovery. The fixture must never inherit or operate an existing deployment configuration.

## Workstation evidence consistency

Run `python -m rehearsal.quality_repeat` for the [fixed original/repeat audit](WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december). Exit 0 is diagnostic completion, including mismatches; inspect recorded-dimension and output flags separately. Missing metadata or matching failed requests do not establish reproducibility. The tool does not compare timing/costs or close pending quality/staging gates.

The [offline consistency checks](QUALITY-EVIDENCE-INTEGRITY.md) re-score retained synthetic answers and reject duplicate dataset/prompt runs. This prevents contradictory flags or silently overwritten failures from becoming local quality evidence. Original measurements and frozen review/policy remain unchanged. This does not authenticate reports or integrate the workstation policy into deployment enforcement.

## Final comparison provenance

Retain the three GPU semaphore warnings while interpreting them with the [read-only/CPU follow-up](SEMAPHORE-WARNING-2026-12-11.md). The installed tracker attempts cleanup after warning; a controlled CPU case removed its known name automatically, with zero visible namespace entries before/after. No manual deletion, warning suppression or shutdown-policy change was performed. Actual vLLM unregister cause and original semaphore outcomes remain unverified.

The [11 December owned-GPU repeat](WORKSTATION-REPEAT-2026-12-11.md) exercised current worker lifecycle/checkpoints with the existing dashboard HTTP 200 before/after. Six named log PIDs were absent and compute inventory empty afterward, but three semaphore warnings remain unresolved. Keep raw startup logs private; published reports contain exposed synthetic responses and sanitized metadata. This run did not promote a model or close held-out/staging acceptance.

Serving refuses dirty intended source regardless of launch directory and records that checkout's revision/fingerprint. Use absolute model/work/output paths, a fresh runtime directory and a unique output in an existing directory outside source. Source-tree output is refused; atomic pre-start/in-progress checkpoints can remain after failed saves, so inspect revision/time/stage and exit status. Failure exits 2, cancellation 130; completed source drift remains 1. Checkpoint I/O can perturb sampling/scheduling. [Checks, retention and sharing limits](SERVING-SOURCE-PREFLIGHT.md).

Use a new owned-runtime work directory per attempt; existing startup logs are preserved by exclusive creation. Await lifecycle operations sequentially. To interrupt startup, cancel and await its task before cleanup. Cleanup now retains/waits for pending creation and adopts the returned handle; cancelling cleanup permits retry. A non-returning factory can leave cleanup waiting, and a deferred failed factory requires investigation rather than a success claim or guessed PID. [Operator flow and limits](OWNED-RUNTIME-LIFECYCLE.md).

After a TERM wait expires, cleanup sends KILL and waits up to 10 seconds for confirmed exit. If still unconfirmed, handles/logs remain and restart is refused; investigate and retry cleanup. Defaults are separate 30/10-second awaits, not an overall shutdown/RTO guarantee. [Escalation tests and limits](OWNED-RUNTIME-LIFECYCLE.md#confirming-exit-after-escalation).

Development output must be a unique path in an existing directory outside the checkout. A pre-start checkpoint precedes hardware/runtime work; failed later saves may leave that checkpoint or the latest cohort. Inspect revision/time/stage and command status. Failure exits 2, cancellation 130; completed source drift remains exit 1. [Retention, exception precedence and cleanup limits](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts).

Development can launch outside the checkout without importing that directory's policy or source identity. Relative model/work/output arguments still use the launch directory; use absolute paths. A dirty development checkout remains permitted and fingerprinted. [Reproduction and limits](DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution).

Development comparisons validate and snapshot the entire exposed-data plan before input reads, hardware queries or runtime work. Empty/unknown/repeated selections and any fresh corpus are rejected, including direct calls. [Preflight and reproduction](DEVELOPMENT-PLAN-PREFLIGHT.md). This does not authorize the pending final run.

Final source status, revision and fingerprints use the runner's checkout even when launched elsewhere. Use absolute model/work/output paths because those relative paths still use the launch directory. See [source binding and checks](FINAL-QUALITY-PROVENANCE.md#source-checkout-binding). This does not authorize the pending final run.

The [final quality provenance controls](FINAL-QUALITY-PROVENANCE.md) verify cached files against the archived baseline before startup, record runtime/GPU metadata, and require matching before/after artifacts, frozen settings and successful execution. Metadata alone cannot authenticate a model or establish hardware isolation. Historical reports retain their original missing observations; held-out review and inference remain pending.

## Validation errors and stale approval

The [revalidation failure fix](VALIDATION-ERROR-REVOCATION.md) records unexpected evaluator errors as failed validations, clears the previous approval and preserves a sanitised audit event. Promotion requires successful revalidation. Revocation applies after the failed transaction commits; process termination and in-flight cross-replica reservation are separate concerns. The original failed regression is retained; SQLite and isolated PostgreSQL checks remain distinct from real-model acceptance.

## Cancellation during validation

The [evaluation cancellation follow-up](VALIDATION-CANCELLATION.md) attempts one durable failed-validation record before propagating cancellation, tolerates repeated cancellation during that write and preserves a newer replica decision. Storage failure is reported without claiming revocation. Process termination, cancellation outside evaluation and in-flight cross-replica reservation remain separate boundaries.

## Approval invalidation before revalidation

The [cross-replica startup fix](REVALIDATION-START.md) clears any earlier approval in the durable store before calling the evaluator, with a `validate_start` event and generation advance. This supersedes earlier notes that the prior approval remains available throughout evaluation. Clients must read actual generations; initial validation is unchanged. This is not an exclusive evaluation lease and does not change the frozen quality criteria.

## Paired bilingual error diagnostic

Run `python -m rehearsal.quality_pairs evidence/quality-serving-recovery.json` for the [joint bilingual view](BILINGUAL-ERROR-ANALYSIS.md#joint-englisharabic-correctness--12-december). Read pair transitions and incomplete-pair denominators alongside per-language results: unchanged joint totals can hide regressions. Exit 0 means descriptive completion, not a passing quality gate. Fresh held-out review/inference remain pending.

The [offline exposed-error analysis](BILINGUAL-ERROR-ANALYSIS.md) separates required abstentions from answerable controls and records per-language recoveries/regressions. It reproduces the old Arabic 10/12 total hiding a citation recovery and a required-abstention regression. Strict trace validation is shared with the existing quality comparison; no thresholds or release authorization change. Fresh held-out analysis is unsupported.

## Retained CI continuity failure

The [Kubernetes caller timeout report](CI-CONTINUITY-FAILURE-2026-12-07.md) retains the failed CPU run after the offline error-analysis change: 81/82 requests completed and 40/41 pairs were correct, with one English client timeout and unchanged stable route/Pod. Root cause remains unresolved. A repeat retains the original timeout and continuity assertion; a green result cannot erase this observed failure.

## Correlated Kubernetes fixture diagnostics

The [instrumented timeout investigation](KUBERNETES-CORRELATION.md) adds caller IDs, gateway/upstream timing events and filtered capture before owned cluster cleanup. It preserves timeout, retry and continuity criteria and records transport gaps without treating missing evidence as non-receipt. This fixture-only opt-in is separate from production tracing and does not establish that the two earlier timeouts are fixed.

The offline `rehearsal.correlation_audit` now checks isolated totals, request joins and checkpoint consistency with bounded reads and aggregate/digest-only output. It retains a failed historical diagnostic-list comparison and freezes future probe snapshots against late stream cleanup. New CPU CI requires this audit after the successful drill. See the same runbook for exit codes, input limits and reproduction; consistency cannot establish authenticity, quality acceptance or a timeout repair.

Early replacement evaluations already have probe IDs. The retained English failure is a caller-observed TCP ConnectTimeout, not a missing-ID case. Filtered snapshots now run after early stable/candidate/rollback evaluations before the next Pod replacement, preserving evaluator exit status even when capture fails. Synthetic shell tests cover current-Pod retention, redaction and wrong-context refusal. Collection adds timing overhead and does not establish the timeout's underlying cause.

The bounded offline `rehearsal.replacement_audit` now reproduces the early-stage request joins, retained Pod identity changes and fixed fixture allow/block/allow decisions. It rejects inconsistent case inventories, revisions, identities, receipts or truncated traces, emits aggregates and input hashes, and is required by CPU CI after the existing successful drill. It performs no model/service calls or promotion; see the correlation runbook for limits, exit codes and negative tests.

The [held-out review guard](FINAL-QUALITY-PROVENANCE.md#held-out-review-metadata-and-capture-binding) requires typed approval metadata and timezone-aware chronology before final model/evaluator startup. Offline acceptance additionally binds the captured review to the current validated manifest and run start. Synthetic temporary-directory tests demonstrate failure before requests/runtime creation; they never approve repository labels or run held-out inference. Reviewer identity/authenticity and deployment-policy acceptance remain external prerequisites.

The same runbook documents final-attempt failure retention: phase/type-only diagnostics, completed corpus preservation, cancellation propagation, blocking fallback on decision errors and atomic report replacement. Save failures preserve an older destination, which must not be treated as fresh evidence. Temporary-filesystem/mocked-runtime tests cover these paths; they imply no new model measurement, successful worker cleanup, host-loss recovery or independent acceptance.

Authorized final attempts now require a blocked pre-start checkpoint and source recheck before runtime construction. The output must be in an existing directory outside this checkout; use a unique filename per attempt because the checkpoint replaces that destination. Initial save failure blocks startup, while a failed later save can preserve the blocked checkpoint. This is a present-writability check, not a disk reservation, path-race security boundary or guaranteed final save. Review remains pending and unchanged.

The [per-request generation gate](FINAL-QUALITY-PROVENANCE.md#per-request-generation-observations) now requires consistent token usage, frozen request settings, context reservation and supported finish reasons for the full final comparison. Aggregate profiles separate languages/variants and report stop/length counts without adding a stop-only quality threshold. Captured settings/usage are snapshots; missing old telemetry is never backfilled. This is metadata consistency, not worker authentication, semantic acceptance or serving deployment enforcement.

The [baseline prompt guard](FINAL-QUALITY-PROVENANCE.md#comparison-baseline-prompt-identity) now checks current comparison rules against the original archive and binds the captured reference during replay. A changed baseline blocks before source queries/checkpoint/runtime work. Current rules match; the old suite lacks the newly required explicit reference capture. This is workflow consistency, not proof of measurement authenticity or independent review; frozen prompts/policy/corpora and pending inference remain unchanged.

Use the [evidence index](EVIDENCE-INDEX.md) for scope-labelled measurements and release gates. Its permanent synthetic archive and offline checksum/replay commands work without a cluster, model or expiring Actions artifact. Historical runbooks and older test counts retain their original revisions; use PR #19 for later head checks. None of these replays authorizes the pending final held-out run or private deployment.

The [owned-worker trace](WORKER-SEMAPHORE-TRACE-2026-12-11.md) identifies the model-loading progress-bar lock in one instrumented warning and observes successful tracker unlink. Keep warnings and raw logs; do not manually delete resources, suppress warnings or change shutdown signals on this evidence. The temporary hook is for newly owned diagnostic children only and must not be attached to existing services. Normal-finalizer/unregister cause and exhaustive cleanup remain open.

## Canary restart configuration

For [runtime probe faults](READINESS-PROBE-FAILURES.md), inspect the fixed non-boolean warning or exception-class warning and correct the backend callback to return a boolean. The existing guard can stop the matching canary as `candidate_unready`; cancellation still propagates. A failed state write is still retried under existing behavior, so do not treat a probe result as atomic traffic exclusion or a completed recovery.

If startup reports a [missing persisted canary](CANARY-RESTART-CONSISTENCY.md), restore its original configuration/fingerprint, then use the existing authenticated, generation-checked canary-stop workflow. Confirm canary absence before removing a candidate that is neither active nor required for rollback. An expired persisted rollout also requires that transition. Do not edit shared release tables to bypass the check; no running service/state was changed by these disposable tests.

Usage-accounting update (15 December 2026): [validation, conservative reservations and fixture evidence](USAGE-ACCOUNTING-INTEGRITY.md). Invalid usage cannot refund a counted prompt reservation; live model and staging acceptance remain pending.

Promotion-probe evidence (15 December 2026): [retained Arabic timeout and new per-request diagnostics](PROMOTION-PROBE-DIAGNOSTICS.md). The historical 271/272 completion remains incomplete despite green CI; timeout cause and live acceptance remain open.

Correlation evidence update (15 December 2026): [strict JSON decoding and retained failed traffic replay](CORRELATION-EVIDENCE-INTEGRITY.md). Ambiguous records are refused; the observed ConnectTimeout and open release/staging gates remain unresolved.

Workload cleanup update (15 December 2026): [request-owned capacity release and idempotent usage settlement](WORKLOAD-COMPLETION-OWNERSHIP.md). Duplicate cleanup cannot release another request or refund a settled charge; model/staging acceptance remains pending.

Document consumer update (15 December 2026): [normal completion envelope required before proposal review](DOCUMENT-COMPLETION-ENVELOPE.md). Malformed/truncated/refusal/tool responses fail closed; synthetic review does not establish model or pilot acceptance.

Document failure update (15 December 2026): [verified gateway correlation retained on failed/cancelled requests](DOCUMENT-FAILURE-CORRELATION.md). Inference completion remains separate from application acceptance; unverified receipts and partial output are not promoted.

Local release update (16 December 2026): [complete bounded smoke responses and approval revocation during revalidation](LOCAL-SMOKE-COMPLETION.md). This lightweight controller remains separate from managed/frozen quality acceptance.

Promotion traffic policy (16 December 2026): [strict observed-request gate and retained 333/334 blocking replay](PROMOTION-TRAFFIC-GATE.md). Every observed request must complete correctly with a matching checkpoint; this is separate from frozen model and live-staging acceptance.

Recovery evidence now requires a completed, correct baseline and post-outage probe. [Correctness-bound recovery](RECOVERY-CORRECTNESS.md) documents retry accounting, local fixture checks and the historical missing-baseline limitation; model and staging acceptance remain pending.

[Recovery deadline accounting](RECOVERY-DEADLINE-ACCOUNTING.md) retains inference attempts interrupted by the observer deadline, preserves external cancellation and rejects contradictory deadline claims in readiness review. No new model or full-service recovery acceptance is implied.

[Evaluation sampler validation](SAMPLER-EVIDENCE-INTEGRITY.md) rejects ambiguous JSON and malformed response frames, preserving failed-request denominators in synthetic quality/load checks. Historical scores remain source-bound; no new model or held-out acceptance is claimed.

[Failure-path audit collection](FAILED-REHEARSAL-AUDITS.md) runs offline evidence gates in separate non-cancelled CI steps, preserving the original failure and later audit reports. The archived retirement and traffic timeouts remain blocked and unresolved.

## Offline documentation validation

Run `python -m rehearsal.documentation_links` from the repository root. Engineering CI blocks on exit 1 and retains the JSON report on non-cancelled runs. [Scope, reproduction and limitations](DOCUMENTATION-LINK-CHECK.md); no network/model/service call occurs.

## Explicit advisory quality criteria

[Operator language floors](READINESS-QUALITY-CRITERIA.md) are now required when compiling measured quality with `rehearsal.production_review`: supply both `--minimum-english` and `--minimum-arabic`. Stricter report minima remain enforced; effective criteria are displayed and digest-bound for both hosting endpoints. This advisory compiler does not replace frozen final-release acceptance.

## Load-answer correctness

[Recorded probe answers and language mix](LOAD-PROBE-CORRECTNESS.md) now constrain hosting eligibility and advisory capacity separately from completion. Standard profiles require per-language `exact_match` counts; ineligible endpoints cannot support normalized cost comparison. This is summary consistency, not model, billing or production acceptance.

[Performance-summary consistency](LOAD-PERFORMANCE-CONSISTENCY.md) now requires recorded elapsed time and reconciles rate/count/latency using capture-rounding bounds. Contradictions are invalid input; this does not authenticate measurements or change performance targets.

[Historical replay classification](REPLAY-OUTCOME-CLASSIFICATION.md) distinguishes reproduced baseline failures (exit 1 with the pinned test result) from invalid/stale setup (exit 2). The historical replay artifact is preserved; neither result authorizes release.

[Exact quality threshold decisions](QUALITY-THRESHOLD-PRECISION.md) use a shared context-isolated comparison for release summaries and hosting eligibility. Synthetic regressions and unchanged acceptance limits are documented separately from real-model results.

[Evaluator/cycle decision consistency](QUALITY-DECISION-CONSISTENCY.md) extends exact grading across report status and release-cycle language/category/revision scores; cycle evidence retains an exact criterion string beside its legacy display number.

[Release-cycle inputs and command criteria](QUALITY-CYCLE-INPUTS.md) preserve exact decimals through the entry point and reject malformed/unaccounted request rows. Mocked baseline blocking and post-promotion rollback remain separate from real-model release acceptance.

[Release-cycle rollback confirmation](QUALITY-ROLLBACK-CONFIRMATION.md) requires a matching receipt and independent state read before reporting restoration; HTTP success alone is insufficient. Unconfirmed outcomes require inspection, not an automatic mutation retry.

[Application workload failure accounting](WORKLOAD-FAILURE-ACCOUNTING.md) retains failed case positions and continues the finite batch without retries; failures remain in release-score denominators. Cancellation journaling and real-model/staging acceptance remain separate pending work.

[Optional workload attempt journal](WORKLOAD-ATTEMPT-JOURNAL.md) preserves sanitized start/result/cancellation receipts in a new local file. In-flight outcomes remain unknown; journals are not promotion inputs or crash/power-loss acceptance.

[Read-only journal inspection](WORKLOAD-JOURNAL-INSPECTION.md) checks pinned identity, record pairing and counters with bounded input; complete collection structure is separate from correct answers, remote outcomes and release acceptance.

[Optional release-cycle phase journals](PHASE-WORKLOAD-JOURNALS.md) retain baseline/post-promotion collections in a new local directory. Persistence failures block baseline transitions or fail post-probe acceptance; cancellation and uncertain control actions still require state/history inspection.

[Restore manifest record validation](RESTORE-MANIFEST-VALIDATION.md) requires strict JSON shapes/types before source/restored content can support archive publication. Local mocked checks, disposable PostgreSQL CI and live/off-host restore acceptance remain distinct.

[Release-cycle receipt consistency](RELEASE-CONTROL-RECEIPTS.md) requires matching validation approval and confirmed promotion route/generation before post-probe acceptance. Uncertain promotion results require state/history inspection; no mutation retry or guessed rollback is issued.

[Dashboard restore intake consistency](RESTORE-INTAKE-CONSISTENCY.md) requires schema-2 verifier flags/content evidence and explicit target binding; failure reports cannot become passed checks from row counts alone. Environment and data-loss claims still require independent acceptance.


Dashboard bilingual report imports now require explicit operator language criteria and preserve exact decimal text through the API and policy-bound compiler. Optional category floors remain explicit. Imports are advisory and do not grant promotion authority or final held-out acceptance. See [dashboard criteria and verification](DASHBOARD-QUALITY-CRITERIA.md).


[Retained switchback failure and pre-cleanup diagnostics](SWITCHBACK-FAILURE-CAPTURE.md) preserve the 17 December English ConnectTimeout as a blocking offline replay. Only failed/blocked owned CPU stages add filtered snapshots and fixed held-stream markers; original results and thresholds remain. No network-cause fix, model acceptance or live staging is claimed.


[Bounded diagnostic capture](CORRELATION-CAPTURE-BOUNDS.md) adds a collector-group deadline, per-command kill escalation, a sixteen-pod log cap and explicit timeout markers. Partial evidence and original gate outcomes remain; this is diagnostic process control, not serving recovery or a network-cause fix.


[Capture-marker audit controls](CAPTURE-MARKER-AUDITS.md) block explicit error or incomplete-capture sentinels even when request receipts match. Marker bytes are digest-bound without content export; legacy marker absence is not proof of completeness. Original quality gates, failures and acceptance dependencies remain unchanged.


[Development phases in the dashboard and portal](DEVELOPMENT-PHASES-UI.md) share a read-only seven-phase catalog, recorded review metadata and evidence/prerequisite links. The protected console API retains reader authorization; public demo data excludes private reviewer fields. Planning status does not approve labels, start workloads or authorize release.


[Approval ownership in operations and handover](APPROVAL-POLICY-VISIBILITY.md) now uses the running gateway assessment alongside persisted state. Foreign/inherited/unavailable ownership holds relevant controls and labels stored canaries accurately; default persistent limitations and all server gates remain. No policy was enabled or distributed durability/production acceptance claimed.

[Cooperative backup copy budget](BACKUP-COPY-BUDGET.md): `python -m rehearsal.state_backup --source APPROVED.sqlite --destination NEW-SNAPSHOT.sqlite --copy-timeout-seconds 30`. Default 30 seconds, finite range `(0, 300]`; timeout exits 1, invalid CLI input exits 2. Resolve contention and inspect state/destination before an explicit retry. Restore validation, flush/publication and OS stalls are outside the copy budget; overall supervision and recovery acceptance remain separate.

[Restore copy-budget usage](RESTORE-COPY-BUDGET.md): set `--restore-copy-timeout-seconds` on `rehearsal.staging_checks` (default 30; finite `(0, 300]`). One budget covers two copies; timeout exits 2 with no successful JSON. Resolve contention before a deliberate rerun. This is not a hard whole-command/thread deadline; reconcile interrupted operations and keep actual staging acceptance pending.

[SQLite restore integrity](SQLITE-RESTORE-INTEGRITY.md): inspect schema/content/sequence flags and explicit comparison scope. A mismatch blocks the existing release-state check and publisher; table/aggregate-row limits raise rather than truncate. No automatic retry/overwrite is added. Copy time budgets exclude SQL comparison; representative storage, external supervision, private permissions and RPO/RTO acceptance remain separate.

[Staging response policy](STAGING-RESPONSE-CONTRACT.md): positive readiness/application/operator observations require completed HTTP 200 JSON objects and their declared protocol fields. Invalid bodies retain false flags and other completed observations; transport errors still abort through the existing error path. Inspect the failed observation rather than assuming credentials were denied. Per-request timeouts are not a whole-command/body-memory bound.

[Current staging receipt requirements](STAGING-EVIDENCE-INTAKE.md): missing legacy-era logical proof becomes a failed current restore check, while malformed/unsupported records are input errors. Retain original artifacts and collect new valid evidence in the approved environment; do not backfill flags or infer acceptance from declarations. Existing stored reviews are unchanged.

[Retained switchback incident](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md): use the source-bound offline ZIP/audits before proposing another experiment. The pre-gate network denial was expected; actual failure was one post-restoration English ConnectTimeout. Matching route metadata is not serving recovery, and earlier passing probes do not override the failed gate. Cause is unresolved; do not raise timeouts, drop the request or retry unchanged for a green result.

[Early promotion capture](PROMOTION-ROUTE-FAILURE-CAPTURE.md): inspect release-<stage>-correlation for failed promotion-preflight/live/restored observations in the admission rehearsal. Collection is bounded and best effort; retain incomplete-capture warnings and the failed gate. No timeout increase, automatic retry or acceptance waiver is introduced; the retained restored-route timeout remains unresolved.
