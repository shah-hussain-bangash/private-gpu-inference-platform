# System and data architecture

[Backup publication portability](BACKUP-PUBLICATION-PORTABILITY.md) separates consistent snapshot/file-flush/no-overwrite receipts from directory durability and permission acceptance. Windows returns explicit unsupported/unverified capabilities; POSIX directory-sync failure remains an error. Backup copying preserves pending release intents without clearing them.

[Durable primary replay intents](DURABLE-EVIDENCE-CHECKS.md) now precede candidate evidence reads. Successful promotion/canary transitions consume their matching intent with the existing state/audit transaction; failed or interrupted checks hold candidate use across reconstruction. This changes policy identity without a schema migration. Contention and intended-environment acceptance remain separate.

The [basic-gateway readiness boundary](READINESS-PROBE-FAILURES.md#basic-gateway-readiness--21-december-2026) now matches the managed boolean-true contract. Invalid callback values return 503 with fixed warnings. Liveness, fixture-only status, cancellation, frozen quality and actual worker acceptance stay separate.

[Stream delivery budgets](STREAM-DELIVERY-DEADLINE.md) now apply the existing outer response deadline to local, memory and shared workload modes. Generation completion and confirmed client receipt remain distinct. [Current capability classification and acceptance backlog](DEVELOPMENT-STATUS.md).

[Per-response stream state](UPSTREAM-STREAM-CONTRACT.md) now validates frames before exposing their text, enforces a single completion/finish and one aggregate usage, and commits metadata only after valid [DONE]. Optional missing identity metadata stays compatible; reported values are checked, not attested. Buffered and streaming error semantics remain distinct.

[Process-owned approval scope](PROCESS-OWNED-APPROVALS.md) adds an optional in-memory instance/creator-process check before existing candidate evidence replay and stamps only existing approval JSON. Saved pending state survives construction but cannot imply current ownership; normal audited revocation still runs. No shared schema was migrated, and the mode rejects shared PostgreSQL.

[Single-store evidence journal](LOCAL-EVIDENCE-FENCE.md) adds optional cross-process hold persistence without a primary/shared schema migration. Candidate replay reads a monotonic ceiling; journal identity is policy-bound. Dual-write failure remains process-local, and shared PostgreSQL mode is refused. Equivalent timeout/canary policy values are normalized across JSON reload.

[Disposable network counter capture](NETWORK-COUNTER-DIAGNOSTICS.md) complements existing caller/gateway/upstream traces with caller/Pod/node namespace aggregates. Before/after comparisons refuse namespace changes, resets and reversed clocks; they do not attribute request failures or change production serving.

[Offline worker-manifest bridge](OFFLINE-WORKER-MANIFEST.md) reuses staged-model hashing, adds strict prompt/profile/image metadata, and binds optional private manifest references to catalog pins before backend/database construction. Manifest profiles enforce request bounds and seed in the vLLM adapter; actual loaded-state/header issuance remains unimplemented.

[Worker declaration consumer](WORKER-IDENTITY-CONSISTENCY.md) adds optional per-revision response-header pins at the vLLM adapter, checked on readiness/catalog/tokenization/generation. Pins enter release policy without changing stored revision fingerprints. It verifies declared consistency only; no verified manifest producer or loaded-weight/prompt/profile attestation is claimed.

The [frozen workstation admission mode](FROZEN-RELEASE-ADMISSION.md) replays pinned reviewed final evidence before candidate release, without starting inference or falling back to legacy evaluation. Its receipt binds suite/review/contract/source and declared serving identity. Current real review is pending, so admission is blocked. Live worker/prompt attestation, initial-state acceptance and production operations remain separate dependencies; legacy stays the compatibility default.

The [managed release evidence guard](RELEASE-EVIDENCE-BINDING.md) pins actual legacy evaluation inputs/sources, retains a report binding and replays it before candidate use. Observed drift atomically revokes approval/canary without changing active/previous revisions; rollback stays available. A process-local hold covers failed revocation persistence only within that process. This does not bridge the frozen workstation final contract or attest live worker identity.

The [synthetic document journey](SYNTHETIC-DOCUMENT-JOURNEY.md) is a separate opt-in app/database, with an injected role identity and task-gateway/receipt adapter. It pins document/access/workflow/task/revision identity, joins completed gateway observations, checks exact structured support and commits review/audit atomically. Nothing is automatically mounted into the existing service. Trusted in-process policy/identity and fixture labels are not intended-environment acceptance.

The [explicit task contract](KNOWN-TASK-CONTRACT.md) compiles authenticated application-selected extraction/cited-answer requests into the existing serving pipeline. Task/workload/model checks precede inference; tokenizer accounting includes the compiled instructions. Task source digest and permissions join task-enabled release-policy identity. This is a separate unaccepted prompt contract; durable document/task correlation and source ACL checks remain pending.

The [CPU-only external watchdog/WSL bridge](EXTERNAL-WATCHDOG-BRIDGE.md) adds a caller-pinned owned observer, same-snapshot physical/commit checks, bounded strict private RPC, cooperative helper lease and conservative cleanup/overlap receipts. The native cross-OS preflight remains **failed at preparation**, with confirmed cleanup and no workload release. The [fixed descendant scenario](CPU-DESCENDANT-SCENARIO.md) is now implemented and locally checked; actual delegated containment/abort and model startup acceptance remain pending.

The [owned workload containment primitive](WORKLOAD-CONTAINMENT.md) adds paused new-child handshakes, scoped process cleanup, outside-checkout persistent claims and wait/empty-scope receipts. Twenty tests separate simulated cgroup files from two native CPU handshakes; the native read-only WSL delegation check refused startup before any write. External host watchdog/bridge, actual delegated containment and real-model supervision remain pending. [Bounded experiment proposal](BOUNDED-STARTUP-EXPERIMENT.md); no execution authorization follows.

The [dedicated PostgreSQL rollback audit-fault fixture](POSTGRES-ROLLBACK-AUDIT-FAULT.md) adds a separate new loopback CI database, guarded target/empty-schema checks and the actual adapter exception/reopen/retry sequence. Generic full-suite jobs skip this integration; the dedicated CI step must execute it separately. No local database or runtime behavior changes, real-model rollback or service-recovery acceptance follow.

The [rollback audit-write fault control](ROLLBACK-AUDIT-ATOMICITY.md) verifies that a rejected rollback event preserves active/previous revisions, approval, live canary, generation and history across reopening. Removing the owned synthetic fault permits exactly one persisted rollback to the intended previous revision; stale retries remain blocked. Existing behavior passes without runtime changes. This is disposable SQLite evidence, not PostgreSQL fault injection or service recovery.

The [shared evaluation dataset boundary](BILINGUAL-ERROR-ANALYSIS.md#strict-dataset-decoding-before-scoring--12-december) now applies the existing strict JSON decoder before structural/pair validation. All consumers of `load_dataset` reject ambiguous or non-finite JSON; valid prompts/answers and byte hashing are unchanged. This is an input-validation change, with no serving route, prompt selection or release-policy change.

The [offline routing diagnostic](BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december) inspects the current evaluator's annotated-category prefix selection. A prompt-only cue detector matches exposed annotations, but deliberately selected ambiguous fixtures expose its limits. It neither replaces the evaluator nor creates a serving router. A known-task caller contract or separate reviewed routing evaluation is still required; static prefix identity is not answer quality.

The [fixed CPU owner](WINDOWS-HOST-MONITOR.md#owned-timer-cleanup-fixtures--12-december) is separate from guard assessment and serving. It creates only its bounded isolated Python timer, accepts no PID/general command, retains uncertain ownership and requires explicit wait returns before clearing its handle/log. Its trusted coordinator result compiler preserves failure/cancellation and refuses completed status on uncertain cleanup. It is not a model supervisor or external-attestation compiler.

The [live journal guard](WINDOWS-HOST-MONITOR.md#live-freshness-signal--12-december-2026) checks one v2 snapshot against caller-pinned run/source/floor/age and owned-handle liveness. Query-start time prevents a slow query's later write from refreshing old data. Old v1 logs still replay but cannot be live signals. The helper exposes no process-control or release interface; the separate fixture coordinator controls only its own observer/CPU timer. Real-model continuous supervision, validated budget and abort acceptance remain open.

The [Windows host-memory observer](WINDOWS-HOST-MONITOR.md) reads fixed OS performance fields and appends flushed/fsync-requested records outside the source checkout and WSL. The strict prefix reader distinguishes complete observations from missing/torn terminal records. It has no model launch/termination, release or admission interface; external supervisor freshness/ownership and validated host-memory budget integration remain open. It captures aggregate host values, not VM/process attribution.

The [host-event collector](WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up) runs on Windows outside WSL and reads a fixed incident window plus three current counters; its offline arithmetic has no serving/release authority. Host commit and GPU free memory are separate capacities. This retrospective collector is not yet a continuous external supervisor or accepted host-memory admission/abort controller.

The [interrupted allocation trace](WORKSTATION-INTERRUPTION-2026-12-11.md) is an opt-in child-only ctypes symbol observer, outside serving/release paths. It cannot trace native allocation paths that bypass that lookup, and logging changes timing. An environment restart can bypass Python cleanup/final writers; prestart checkpoints need an external interruption sidecar and supervision outside that failure domain. The observed incident establishes neither a root cause nor accepted host-loss recovery.

The [conditional-profile diagnostic](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md#conditional-profile-follow-up) queries two capability attributes before one capped allocation. It remains outside serving/release paths. FABRIC support or inconclusive attributes stop it; it does not import/reproduce the full installed allocator, IMEX or fallback logic. Observed attributes selected the earlier zero-flag profile.

The [native one-granule diagnostic](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) is a standalone archived process, separate from serving/release paths. It creates/releases one physical allocation handle (maximum 2 MiB), without virtual mapping, sharing, kernels, model weights or context-create/retain APIs. Its metadata helper and six CPU controls are separately labelled; no result is imported as quality or deployment acceptance.

The [paired error-analysis CLI](BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary) now shares the finite/unique-key decoder with the direct quality compilers. Its in-memory analysis/cohort scoring and diagnostic-only authority remain separate from byte decoding and release decisions; valid archived results are unchanged. No gateway/model request or live policy integration is added.

The [acceptance handoff](ACCEPTANCE-HANDOFF.md#keep-the-acceptance-scopes-separate) distinguishes two evidence flows: the generic console review compiler assembles source reports/attestations, while the frozen workstation quality compiler checks its separate candidate/review/provenance contract. Neither output authorizes production traffic. Intended-deployment enforcement and independent staging acceptance remain open; this clarification changes no runtime behavior.

Development, serving and final runners now share the [report parent/destination guard](FINAL-QUALITY-PROVENANCE.md#report-storage-parent-and-symlink-boundary). It accounts for atomic replacement of a file symlink rather than assuming writes follow that final symlink. The writer's checkpoint/flush behavior is unchanged; this is an existing-layout check, not a race-resistant filesystem boundary or unique-name reservation.

The [query-only CUDA diagnostic](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#query-only-cuda-capability-observation) is a standalone archived script using a fixed driver-symbol allowlist and no GPU-runtime imports. It sits outside the serving/evaluation/release paths and creates no model/gateway process. It measures capability metadata with local context snapshots, not allocation success, readiness or historical binary identity.

The [final runner's per-evaluation checkpoints](FINAL-QUALITY-PROVENANCE.md#completed-evaluation-progress-checkpoints) use the existing atomic report writer after each completed variant/corpus run. Progress remains blocked and cannot satisfy the final execution envelope. Persistence failure stops later evaluations and uses existing owned-cleanup/finalization handling; there is no automatic resume or per-request persistence.

The [direct quality CLI boundary](FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries) now separates strict report-byte decoding from existing in-memory quality/provenance assessment. Both direct compilers share a finite/unique-key reader; invalid bytes produce no decision JSON. Live gateway parsing, release-state transactions and internal contract readers are unchanged.

The [shortcut diagnostic](BILINGUAL-ERROR-ANALYSIS.md#prompt-only-shortcuts-on-exposed-data--11-december) separates prompt-only deterministic prediction from gold-label cohort scoring over a fixed exposed inventory. It is an offline dataset diagnostic, with no gateway calls, model runtime, release-store writes or fresh held-out input. It does not remove or validate the actual evaluator's category-routing assumption.

The [startup diagnostic](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#offline-allocation-path-inspection) is a separate offline log/source reader. It has no runtime imports, GPU contexts, subprocesses, gateway calls or release-store writes. Its post-event source hashes and frame comparison provide diagnostic evidence, not readiness or historical binary attestation.

The [retained real GPU startup failure](WORKSTATION-STARTUP-FAILURE-2026-12-11.md) demonstrates the boundary between metadata/headroom preflight and successful cache allocation/readiness. These are separate checks. The runner retained a failed startup and attempted owned cleanup; neither a matching manifest nor software CI proves current GPU readiness or final quality acceptance.

Telemetry supervision now has [profile boundary checks](GPU-TELEMETRY-LIFECYCLE.md#profile-boundary-failure-handling) in the session/workstation runners. These stop later operations after observed monitor failure while preserving completed checkpoints and error precedence. This is separate from immediate request cancellation, the helper's retained process ownership, and deployed release-policy enforcement.

GPU sampling uses an [owned async query lifecycle](GPU-TELEMETRY-LIFECYCLE.md): query deadline, separate cleanup deadline, shielded creation/drain/wait tasks and a process-local unconfirmed registry. Fatal cleanup errors abort sampling and block replacement queries; retry is restricted to the original loop. It adds no database state or deployed release-policy enforcement.

Post-start [physical GPU discovery](SERVING-SOURCE-PREFLIGHT.md#post-start-gpu-discovery) uses the bounded metadata helper on an executor thread and requires one canonical UUID. Its failure joins the existing report/owned-worker cleanup path before gateway construction. It does not set device masks or authenticate model-to-device placement.

The development and serving runners share a [bounded pre-start metadata capture](SERVING-SOURCE-PREFLIGHT.md#bounded-pre-start-metadata) helper. Query timeouts enter existing checkpoint/failure retention before model construction; this is separate from the final runner's existing runtime snapshot, post-start GPU monitoring and worker lifecycle.

The [workstation evidence auditor](WORKSTATION-EVIDENCE-AUDIT.md) is an offline reader joining fixed artifact manifests, the versioned decision replay and exposed-error diagnostic. CPU CI retains its compact ledger. It has no model/client or release-store write path and supplies consistency evidence rather than deployed enforcement or independent provenance authentication.

The offline [completion gate](FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency) cross-checks evaluation, finalization and report-stage metadata and rejects failure/stale-work markers. It is separate from request-quality scoring, observed runtime cleanup and serving release enforcement. Versioned replay preserves the prior decision when the metadata check becomes stricter.

Offline evaluation binds [held-out dataset identity](FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) through path, content digest and declared dataset identifier. The independent review digest must match loaded bytes before sampling. This control belongs to the evaluation process; it does not add a gateway authorization boundary or deploy the workstation policy as serving enforcement.

## Logical architecture

```mermaid
flowchart LR
  App["Approved application"] --> G["Private gateway"]
  G --> S["Versioned vLLM service"]
  S --> GPU["Kubernetes GPU node"]
  G --> T["Metrics and audit"]
  S --> T
```

The gateway validates workload identity and policy, bounds request size and generation, then forwards to the active revision. vLLM streams results back through the gateway. The serving endpoint is reachable from the approved gateway and health path within the serving environment. The external comparison endpoint is reachable only from an isolated benchmark runner and receives synthetic fixtures only. It is not a fallback for production requests.

### Request contract

One chat-generation route accepts a model alias, bounded messages and bounded generation parameters. Workload identity comes from a verified token. The gateway assigns an opaque correlation ID and returns structured error categories with that ID. Streaming clients receive a documented terminal outcome. Unauthorized requests fail before routing, quota or saturation errors provide a bounded retry signal, and work stops when timeouts or cancellation allow safe termination. The client never automatically retries a partially streamed response. Readiness is distinct from process liveness and requires the intended model to be ready to serve.

### Release and comparison paths

An approved build records the model weight digest, tokenizer revision, image digest, runtime and driver compatibility, and artifact origin. A release operator starts a candidate revision and routes only the selected validation traffic to it. Rejected candidates route back to the last accepted revision. A simultaneous live canary requires enough capacity for both revisions. A one-GPU sequential rehearsal measures rollback including model reload, without claiming continuous serving.

A frozen synthetic Arabic–English dataset, evaluation rules and load profile produce run manifests and measurements for private and managed test endpoints. The architecture decision compares configurations after quality and latency checks using the same workload and explicitly defined cost windows.

## Data inventory and lifecycle

| Data | Owner and handling |
| --- | --- |
| Prompt and generated response | Application owner. Transient processing in the serving environment, without payload logging or persistent cache in the baseline. Any retention needs a documented purpose and approval. |
| Identity and request metadata | Platform owner. Retain minimal identifiers, timestamps, status and revision for authorized troubleshooting. Restrict access and record approved retention before staging. |
| Model and release manifests | Release owner. Store signed or integrity-verified metadata and approved artifacts in a restricted registry. Preserve the last accepted revision for rollback. |
| Benchmark dataset and results | Evaluation owner. Synthetic or explicitly publishable inputs with version, language, expected result and provenance. Public evidence contains approved aggregates and reproducible configuration. |
| Metrics, audit and cost | Operations and budget owners. Separate aggregate metrics from access and release events. Use bounded metric dimensions, protected timestamps and approved retention. Publish only redacted summaries. |

## Architecture decisions to review

| Decision | Baseline choice and trade-off |
| --- | --- |
| Hosting | Compare private and approved managed hosting on the same synthetic workload. Private hosting offers deployment control and adds GPU operations and utilization risk. |
| Runtime and orchestration | Use vLLM on Kubernetes as the target where hardware supports it. Use a deterministic local backend first to exercise contracts. Select the actual GPU/model pair using memory and benchmark evidence. |
| Release capacity | Use sequential release rehearsal on one GPU. Require separately verified parallel capacity before enabling a live canary. |
| Network and data boundary | Private serving path with explicit inbound identity and controlled egress. No automatic export to the managed comparison service. |
| Availability | One GPU is the test scope. Production node-loss recovery needs a replacement-capacity plan or redundant capacity, with the chosen design justified against the required recovery objective. |

References · [vLLM serving](https://docs.vllm.ai/en/latest/serving/online_serving/) · [Kubernetes probe behavior](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

## Frozen bilingual comparison boundary

The [development label packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md) is a read-only generated document tied to captured dataset bytes. It displays reviewer blanks and separates the public author key; it has no review-submission endpoint, inference path or release-state writer. Text equality is separate from semantic review and approval.

The [synthetic development pack](BILINGUAL-DEVELOPMENT-STRESS.md) lives in a separate development directory and is absent from current execution selectors. Its offline checker reuses dataset validation/prompt-only rules, not serving or final-run dispatch. Author rationales stay outside prompt strings; no release/candidate binding changes.

The [workstation policy](../evaluation/workstation-quality-policy-v1.json) adds count-based language floors, complete citation/abstention checks and baseline-correct challenge regression checks. Candidate freeze precedes the fresh corpus; exact-dataset independent review is required before final inference. Old holdout/challenge are exposed regression sets. Prompt selection receives category metadata from the evaluator; production task classification is not validated.

The serving runner uses a disposable HTTP gateway and cached vLLM process. Process restarts are separate from CPU release persistence and historical Kubernetes failure rehearsals. The offline decision never changes live state. Enforcing the approved policy and demonstrating real-model canary/rollback remain deployment requirements. File hashes and a passing local decision are not independent production acceptance.

## Isolated restore boundary

The [PostgreSQL verifier](POSTGRES-RESTORE-REHEARSAL.md) separates a dump/restore target from the source and validates public application row/sequence contents before archive publication. Before/after source manifests require a quiescent operator window and are not exported-snapshot/PITR evidence. The CI fixture uses the real schema with deterministic inference backends; post-restore gateway requests prove only local fixture state usability. Gateway failover, off-host retention and complete service recovery are separate designs and acceptance gates.

## Caller-directed standby boundary

The [owned gateway fault check](GATEWAY-CRASH-REHEARSAL.md) uses separate gateway processes over temporary SQLite or a dedicated CI PostgreSQL fixture. A caller explicitly switches origins after one failed probe; it does not provide a production load balancer. Interrupted streams are not replayed. Shared release state and generation fencing remain the routing authority for surviving/replacement gateways; host, ingress and database availability need independent staging validation.

## Workstation evidence consistency

The [recorded-repeat comparator](WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december) is an offline consumer of the exposed trace validator. It separates settings/artifact/platform agreement from complete retained-output agreement and keeps declared source changes visible. It adds no serving path, policy gate or release-state write.

The [offline consistency checks](QUALITY-EVIDENCE-INTEGRITY.md) re-score retained synthetic answers and reject duplicate dataset/prompt runs. This prevents contradictory flags or silently overwritten failures from becoming local quality evidence. Original measurements and frozen review/policy remain unchanged. This does not authenticate reports or integrate the workstation policy into deployment enforcement.

## Final comparison provenance

The [11 December real-model repeat](WORKSTATION-REPEAT-2026-12-11.md) exercised the separate owned vLLM worker and loopback gateway under current checkpoint/lifecycle code. The offline compiler still blocks release: matching pre/postflight sidecars are separate observations, not backfilled final-run fields or gateway promotion authority. Existing application service/state were not replaced.

Serving now shares finite atomic persistence with development/final runners. Pre-start and per-cohort/profile/trial checkpoints retain progress; primary and nested monitor/observer/gateway/runtime cleanup failures have separate records and measurement/execution states. [Failure flow and limits](SERVING-SOURCE-PREFLIGHT.md#retaining-serving-failures-and-partial-results).

All three workstation runners now use explicit checkout roots for Git/source attribution. Serving checks cleanliness before constructing the runtime; its workload and recovery flow are unchanged. [Serving boundary and remaining report limitations](SERVING-SOURCE-PREFLIGHT.md).

Development, final and serving runners share guarded `OwnedVllm` lifecycle transitions. A shielded creation task survives caller cancellation; cleanup adopts its eventual process handle before signalling. Start/stop overlap is refused, retained tasks/handles/logs require cleanup and log creation is exclusive. [State boundary, outcome capture and factory limits](OWNED-RUNTIME-LIFECYCLE.md).

For an adopted child, the existing 30-second TERM wait now escalates to a bounded 10-second post-KILL confirmation wait. Timeout retains state and propagates failure instead of claiming cleanup; a missing process group still requires handle confirmation. [Escalation scope](OWNED-RUNTIME-LIFECYCLE.md#confirming-exit-after-escalation).

Development and final reports share finite atomic persistence in `rehearsal.report_store`. Development now separates evaluation/execution/finalization status and retains primary versus cleanup failures. [Failure flow and limits](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts).

Development policy bytes, Git revision and before/after source fingerprints use the runner checkout, matching the evaluator's dataset location rather than the launch directory. [Attribution boundary](DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution).

The development runner snapshots a validated tuple plan before metadata/runtime construction; CLI and direct entry points share the same exposed-dataset/unique-selection policy. [Plan boundary and limits](DEVELOPMENT-PLAN-PREFLIGHT.md).

The final runner binds Git status/revision and source inventory/file reads to its own checkout. The shared fingerprint helper accepts an explicit root while preserving existing callers' default. See [source binding](FINAL-QUALITY-PROVENANCE.md#source-checkout-binding).

The [final quality provenance controls](FINAL-QUALITY-PROVENANCE.md) verify cached files against the archived baseline before startup, record runtime/GPU metadata, and require matching before/after artifacts, frozen settings and successful execution. Metadata alone cannot authenticate a model or establish hardware isolation. Historical reports retain their original missing observations; held-out review and inference remain pending.

## Validation errors and stale approval

The [revalidation failure fix](VALIDATION-ERROR-REVOCATION.md) records unexpected evaluator errors as failed validations, clears the previous approval and preserves a sanitised audit event. Promotion requires successful revalidation. Revocation applies after the failed transaction commits; process termination and in-flight cross-replica reservation are separate concerns. The original failed regression is retained; SQLite and isolated PostgreSQL checks remain distinct from real-model acceptance.

## Cancellation during validation

The [evaluation cancellation follow-up](VALIDATION-CANCELLATION.md) attempts one durable failed-validation record before propagating cancellation, tolerates repeated cancellation during that write and preserves a newer replica decision. Storage failure is reported without claiming revocation. Process termination, cancellation outside evaluation and in-flight cross-replica reservation remain separate boundaries.

## Approval invalidation before revalidation

The [cross-replica startup fix](REVALIDATION-START.md) clears any earlier approval in the durable store before calling the evaluator, with a `validate_start` event and generation advance. This supersedes earlier notes that the prior approval remains available throughout evaluation. Clients must read actual generations; initial validation is unchanged. This is not an exclusive evaluation lease and does not change the frozen quality criteria.

## Paired bilingual error diagnostic

The [joint bilingual view](BILINGUAL-ERROR-ANALYSIS.md#joint-englisharabic-correctness--12-december) is another offline consumer of the existing exposed trace validator. It counts strict success/completion per annotated English–Arabic pair and retains the full baseline/candidate state transition table. No serving route, release-state write or quality policy changes.

The [offline exposed-error analysis](BILINGUAL-ERROR-ANALYSIS.md) separates required abstentions from answerable controls and records per-language recoveries/regressions. It reproduces the old Arabic 10/12 total hiding a citation recovery and a required-abstention regression. Strict trace validation is shared with the existing quality comparison; no thresholds or release authorization change. Fresh held-out analysis is unsupported.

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

## Persisted canary configuration

The separate [runtime readiness helper](READINESS-PROBE-FAILURES.md) now accepts only boolean probe results and converts ordinary callback faults to unready without swallowing cancellation. This keeps the existing canary guard available for its generation-checked stop path. No admission reservation, schema or full-service recovery capability is added.

The [restart consistency guard](CANARY-RESTART-CONSISTENCY.md) requires the persisted canary revision in configuration, alongside the existing active/rollback references. The shared SQLite/PostgreSQL initializer checks this inside its write transaction; rejection preserves rollout/generation/history and rolls back prospective inserts. A matching reopen preserves the existing window and identity. This adds no lease, automatic rollback or real-model acceptance.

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

## Explicit advisory quality criteria

[Operator language floors](READINESS-QUALITY-CRITERIA.md) are now required when compiling measured quality with `rehearsal.production_review`: supply both `--minimum-english` and `--minimum-arabic`. Stricter report minima remain enforced; effective criteria are displayed and digest-bound for both hosting endpoints. This advisory compiler does not replace frozen final-release acceptance.

## Load-answer correctness

[Recorded probe answers and language mix](LOAD-PROBE-CORRECTNESS.md) now constrain hosting eligibility and advisory capacity separately from completion. Standard profiles require per-language `exact_match` counts; ineligible endpoints cannot support normalized cost comparison. This is summary consistency, not model, billing or production acceptance.

[Performance-summary consistency](LOAD-PERFORMANCE-CONSISTENCY.md) now requires recorded elapsed time and reconciles rate/count/latency using capture-rounding bounds. Contradictions are invalid input; this does not authenticate measurements or change performance targets.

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

[SQLite backup copy budgets](BACKUP-COPY-BUDGET.md) use monotonic progress checks around 256-page backup steps and lock retries, with a read-only source and isolated candidate. Expiry prevents candidate publication and releases owned resources. Successful receipts explicitly deny a hard wall-clock bound; downstream validation/publication and the separate restore tool are unchanged.

[One restore-copy budget](RESTORE-COPY-BUDGET.md) spans both isolated SQLite copy stages with monotonic progress checks. The collector passes the configured limit into its worker thread and propagates timeout; identity and SQL validation remain outside this cooperative allowance. Backup and restore share budget validation without changing publication behavior.

[Logical SQLite restore checks](SQLITE-RESTORE-INTEGRITY.md) compare the first isolated snapshot against its restored copy, avoiding later-live-source drift. Schema, typed visible row multiplicity and sequence mismatches conservatively clear the legacy acceptance flag, so existing publisher/collector gates fail closed. This is declared logical fidelity, not physical bytes/implicit rowids or independent source authentication.

[Strict staging observations](STAGING-RESPONSE-CONTRACT.md) retain the seven-request role sequence while rejecting ambiguous/non-object/error success bodies and malformed application/release fields. Request/body correlation is checked without forcing equality between a compatibility alias and returned public model. This protocol observation does not grade answer correctness or attest loaded identity.

[Consistent advisory staging compilation](STAGING-EVIDENCE-INTAKE.md) consumes typed identity/restore assertions and shared logical-comparison scope/limits. Current failures and legacy missing proof cannot become passed restore checks. Compilation does not mutate stored reviews, serving state or release approvals; it remains separate from intended-environment acceptance.

[Early promotion diagnostics](PROMOTION-ROUTE-FAILURE-CAPTURE.md) extend the existing failure-only observe_release branch to promotion-preflight, promotion-live and promotion-restored. Collection precedes the caller's failed-gate cleanup and preserves observation status; it is neither an atomic failed-packet snapshot nor a serving-recovery or causal network fix.
