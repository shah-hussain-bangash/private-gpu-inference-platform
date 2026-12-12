# Security policy

The [dedicated PostgreSQL rollback audit-fault fixture](docs/POSTGRES-ROLLBACK-AUDIT-FAULT.md) adds a separate new loopback CI database, guarded target/empty-schema checks and the actual adapter exception/reopen/retry sequence. Generic full-suite jobs skip this integration; the dedicated CI step must execute it separately. No local database or runtime behavior changes, real-model rollback or service-recovery acceptance follow.

The [rollback audit-write fault control](docs/ROLLBACK-AUDIT-ATOMICITY.md) verifies that a rejected rollback event preserves active/previous revisions, approval, live canary, generation and history across reopening. Removing the owned synthetic fault permits exactly one persisted rollback to the intended previous revision; stale retries remain blocked. Existing behavior passes without runtime changes. This is disposable SQLite evidence, not PostgreSQL fault injection or service recovery.

The [dataset decoder](docs/BILINGUAL-ERROR-ANALYSIS.md#strict-dataset-decoding-before-scoring--12-december) now rejects duplicate decoded keys and non-finite values before scoring, including ignored nested metadata. Explicit shape checks prevent malformed fields from reaching request construction. These checks preserve original-byte hashes and exact strings; finite extension fields remain allowed. They authenticate neither the author nor label correctness and introduce no file-size/depth budget. Frozen hashes, independent review and release gates remain separate.

The [routing cue audit](docs/BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december) accepts no CLI dataset/path selector and publishes only synthetic IDs, aggregate counts and hashes. Its fixed-file identity checks are workflow guards, not protection against a modified checkout. AST recognition is current-source observation, not historical payload authentication. Task metadata is distinct from answer labels; no private-document anonymization or independent label approval is provided.

The [CPU fixture owner](docs/WINDOWS-HOST-MONITOR.md#owned-timer-cleanup-fixtures--12-december) starts a fixed isolated (`-I -S`) Python timer through its own handle, with no arbitrary-command/PID-adoption interface. Unconfirmed cleanup retains ownership and cannot yield a completed fixture result. This restricts the test coordinator; it is not a hostile-code sandbox, signed attestation, model-control permission or proof of exhaustive resource cleanup. Private timer logs stay outside the repository; only sizes/hashes are retained publicly.

The [host guard](docs/WINDOWS-HOST-MONITOR.md#live-freshness-signal--12-december-2026) adds per-run correlation, source/floor binding, strict UTC ordering and caller-owned-handle liveness checks. Nonces and hashes are public correlation data, not credentials, signatures or writer authentication. A party controlling the file/caller can forge inputs; there is no remote attestation, hostile-writer defence or atomic capacity reservation. The signal grants no process-control/release authority and conservative clock holds require operator handling.

The [Windows memory observer](docs/WINDOWS-HOST-MONITOR.md) loads the fixed OS performance library through System32 and publishes scalar memory/time fields without host/process IDs or paths. It uses fresh outside-checkout files and requests flush/fsync per record; storage failure leaves incomplete evidence. The reader validates finite JSON/order/counts but does not authenticate the writer or prevent all hostile filesystem races. This is observation only: no workload start/kill, system-setting change or release authority. Library identity and survival across Windows host/power loss remain unattested.

The [read-only Windows collector](docs/WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up) retains raw event XML privately because it contains host/process identifiers. Published fields omit computer names, SIDs, PIDs, VM GUIDs and paths; hashes bind retained bytes without independent authentication. It changes no logging/service/pagefile/WSL settings or credentials, and its diagnostic output cannot authorise startup or promotion.

The [interrupted startup trace](docs/WORKSTATION-INTERRUPTION-2026-12-11.md) uses an opt-in observer only in newly owned diagnostic Python children. Published events omit handles/addresses/PIDs/private paths; raw logs and database copies remain private. ctypes interception is trusted instrumentation, not an isolation boundary or complete native-call trace. Environment loss bypassed final reporting; absent recorded PIDs cannot substitute for a cleanup receipt. Manual dashboard restoration retained the existing database and credentials.

The [conditional-profile diagnostic](docs/CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md#conditional-profile-follow-up) adds attribute 110/128 and profile-specific granularity queries to a capped allocation control. It opens no IMEX channel, exports no handle and aborts on uncertain attributes or FABRIC support. Current source hashing does not authenticate the historical loaded allocator or driver library; a successful small allocation cannot authorise promotion or deployment.

The [one-granule diagnostic](docs/CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) allocates at most 2 MiB and releases only its own successfully created handle. It exports no handle/address/UUID and calls no map/export, kernel, context-create/retain or reset APIs. Use its bounded supervised workflow in the existing trusted driver environment. API release success and process exit are not independent all-resource cleanup or model-capacity acceptance; vendor internals remain untraced.

The [paired error diagnostic](docs/BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary) rejects duplicate/non-finite report JSON and replaces post-argument input errors with a fixed message excluding raw exceptions/paths. Valid diagnostic provenance and synthetic case IDs are still output; this is not a private-document anonymizer or evidence authentication. In-memory callers remain responsible for their upstream decoding. The retained malformed cases demonstrate no promotion bypass.

The [acceptance handoff](docs/ACCEPTANCE-HANDOFF.md) requests existing configuration identifiers and approved secret-delivery references, not secret values in public reports. Console review-format checks do not authenticate independent labels/attestations or authorize production traffic. Its checklist performs no provisioning, credential change, shared-state migration or deployment.

The [report-path fix](docs/FINAL-QUALITY-PROVENANCE.md#report-storage-parent-and-symlink-boundary) refuses a report whose actual parent directory is inside the source checkout even if a final file symlink resolves outside. This prevents that symlink being replaced with an in-checkout report under the checked layout. Temporary POSIX fixtures reproduced the issue; no real credential/report/source exposure or promotion bypass was demonstrated. Concurrent path changes, external-file overwrite prevention and native Windows junction acceptance remain outside this evidence.

The [archived CUDA query](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md#query-only-cuda-capability-observation) calls a fixed query/initialization symbol allowlist, with no context-create/retain, allocation/map or reset APIs. It exports scalars/context-presence flags and sanitised failure type/phase/code, not handles, UUIDs or raw paths. Use a fresh supervised process and the existing trusted driver environment. Driver-library resolution/vendor internals are not attested; this is no arbitrary-native-code sandbox, exclusivity proof or independent acceptance.

The [final evaluation progress reports](docs/FINAL-QUALITY-PROVENANCE.md#completed-evaluation-progress-checkpoints) use the same private, outside-checkout destination and synthetic-trace policy as final reports. They can contain completed synthetic outputs/review metadata; keep them private unless separately sanitised. Their blocked status is not a cleanup receipt, evidence authentication or deployment approval. Tests use mocked review/evaluation only; the real pending labels are unchanged.

The [two direct quality CLI report readers](docs/FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries) reject duplicate decoded keys, non-finite constants and float overflow, and replace post-argument input errors with fixed messages excluding raw exceptions/paths. This does not authenticate evidence, add file-size/resource limits or alter live gateway decoding. Python-object callers must choose an appropriate reader themselves; duplicate keys cannot be recovered after permissive decoding. The retained malformed controls were blocked rather than promoted before the fix.

The [exposed shortcut diagnostic](docs/BILINGUAL-ERROR-ANALYSIS.md#prompt-only-shortcuts-on-exposed-data--11-december) accepts no arbitrary dataset path from the CLI. Its fixed exposed inventory and identity checks prevent routine accidental held-out selection; they are not a boundary against code/data replacement. Output excludes prompt/gold/generated strings but retains synthetic case IDs and hashes. Use only these publishable synthetic corpora; this is not a private-document anonymizer or independent review.

The [offline startup diagnostic](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md#offline-allocation-path-inspection) bounds input bytes and parses fixed source paths without executing them. Output retains hashes and allowlisted numerical fields, excluding raw logs, source snippets and input paths; input-read/parse errors use a fixed message. This is a diagnostic privacy boundary, not authentication of logs, historical runtime identity or a general untrusted-file sandbox. Supply only existing authorised local inputs.

The [failed GPU-startup publication](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md) keeps raw runtime logs private, publishing only digests, aggregate PID/warning counts and allowlisted numerical allocator observations. No hardware UUIDs, credentials or local absolute paths are exported. Targeted marker checks and checksums are consistency/privacy checks, not an independent security audit or exhaustive process-identity proof.

The [monitor/profile boundary checks](docs/GPU-TELEMETRY-LIFECYCLE.md#profile-boundary-failure-handling) preserve existing error objects and cancellation rather than replacing them with a secondary monitor error. Workstation failure reports retain type/phase under their existing redaction policy. This does not add a general exception anonymizer or session partial-report persistence.

The [telemetry ownership guard](docs/GPU-TELEMETRY-LIFECYCLE.md) signals only its own direct helper and retains unresolved handles instead of guessing PIDs. Late task errors are captured as data; known query/startup and cleanup errors expose sanitised messages. Retry on another loop is refused before signalling. This is not durable ownership, hardware attestation or proof about arbitrary descendants; failed factory/host-loss limits remain explicit.

The [GPU discovery smoke report](docs/SERVING-SOURCE-PREFLIGHT.md#post-start-gpu-discovery) records only outcome and source identity, without the hardware UUID. Invalid inventory errors contain no raw IDs; timeout reports retain type/phase only. Executor cancellation and OS/process-creation limits are documented; discovery is not hardware attestation or proof of worker placement.

The [short-lived metadata helper](docs/SERVING-SOURCE-PREFLIGHT.md#bounded-pre-start-metadata) suppresses raw stderr and gives pre-start inventory/version queries a 15-second timeout. Existing report/CLI failure handling records only type and phase, excluding captured command/output/error strings. It manages its own direct subprocess; it does not signal existing services or prove descendant cleanup.

The [offline evidence audit](docs/WORKSTATION-EVIDENCE-AUDIT.md) restricts manifest file inventories, rejects duplicate/nonfinite JSON and emits generic invalid summaries without raw exceptions. It reads retained evidence only and never approves labels or writes release state. Coordinated edits to data/manifests or code can still fabricate consistency; checksums are not independent attestation.

The [completion/finalization gate](docs/FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency) rejects contradictory completed claims and emits only a pass/fail result for execution metadata. Failure payloads are not copied into its result. This is report-consistency validation, not report authentication, proof of resource cleanup or a deployed authorisation boundary.

The [held-out evaluation guard](docs/FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) follows exact file copies and rejects changed bytes retaining the held-out identity before requests. Review must match loaded bytes. This prevents accidental file-alias bypass; an operator able to alter code or relabel/rewrite arbitrary data can bypass it. It is not reviewer authentication, a general data-disclosure boundary or deployed release enforcement.

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

## Workstation evaluation evidence

The [review renderer](docs/BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md) escapes source HTML/Markdown/newlines and includes explicit direction attributes. Synthetic tests verify injected markup remains literal and rendering makes no client/model/state-write call. It displays source text rather than anonymizing it; the fixed source is fictional development material. Collapsed keys are public, not a blinding or authorization boundary.

The [development stress fixture](docs/BILINGUAL-DEVELOPMENT-STRESS.md) contains fictional assistant-authored text and explicit unreviewed provenance, with no supplied private document or model output. Its checker verifies declared stage/class/status and captured bytes, not semantic truth or an authenticated author. Fixed identity and selector exclusions are workflow guards, not protection against a modified checkout. Original held-out review/credentials are unchanged.

The [semaphore audit](docs/SEMAPHORE-WARNING-2026-12-11.md) reads aggregate namespace/source metadata and creates only its own disposable CPU fixture resource. It makes no manual shared-memory unlink call, changes no warning filters/packages and publishes no raw semaphore names or startup logs. A warning/empty namespace alone does not establish persistent leakage or exhaustive cleanup; exact vLLM cause remains open.

Raw output tracing is opt-in and limited to explicitly declared synthetic protocol, CPU or GPU runs. Operator-approved endpoint tracing remains rejected. This declaration does not inspect or de-identify input: use publishable synthetic cases only. Default gateway telemetry still omits prompt/completion payloads.

The [11 December publication](docs/WORKSTATION-REPEAT-2026-12-11.md) contains only exposed synthetic outputs, model hashes and bounded metadata. Raw startup logs remain private; postflight publishes PID/warning counts rather than private process paths. Exact evidence hashes and targeted credential/path-marker checks support consistency, not independent security acceptance or general anonymization. The fresh held-out corpus/review remain unchanged.

Frozen hashes detect artifact mismatch; the local independent-review JSON is not a signed attestation or authorization boundary. A reviewer must assess every pair before its status changes. Final inference refuses pending review before model startup. It does not grant production release permission. Keep independent review records in the approved evidence system.

Owned runners bind to loopback, use temporary tokens, disable downloads/usage reporting, cache outside source and terminate only their own process groups. They are development tools, not production supervisors. Check published artifacts for credentials/private details. [Experiment scope](docs/QUALITY-EXPERIMENT-2026-12-07.md).

## Restore evidence handling

[Restore verification](docs/POSTGRES-RESTORE-REHEARSAL.md) keeps row hashes internal and emits aggregate hashes/counts and revision metadata. Hashes and table names are not anonymization; treat real deployment evidence as private. Never publish private dumps or libpq service files. The disposable CI job uploads only synthetic aggregate JSON, keeps its test dump/configuration ephemeral, and never changes existing private credentials. General restore commands require existing authorized named services and an empty separate target; refusal guards are not an authorization mechanism.

## Gateway fault fixture isolation

The crash rehearsal uses only newly owned POSIX processes, ephemeral loopback listeners and fixture credentials. It filters existing deployment/catalog/libpq/telemetry configuration out of child environments. PostgreSQL mode requires the explicit disposable-fixture flag, a verified-TLS loopback DSN with the dedicated database name and initially empty state. These checks reduce accidental misuse; they do not authorize access to a private deployment or replace approved fault-injection scope.

## Workstation evidence consistency

The [repeat comparator](docs/WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december) uses strict JSON and existing exposed trace validation, rejects ambiguous artifact inventories, and emits statuses/hashes rather than raw prompts/model outputs/free-form provenance. Unknown settings prevent a complete known-schema match without exposing their names/values. Synthetic IDs remain, and a modified checkout can replace fixed inputs; these are consistency controls, not anonymity, authentication or backend attestation.

The [offline consistency checks](docs/QUALITY-EVIDENCE-INTEGRITY.md) re-score retained synthetic answers and reject duplicate dataset/prompt runs. This prevents contradictory flags or silently overwritten failures from becoming local quality evidence. Original measurements and frozen review/policy remain unchanged. This does not authenticate reports or integrate the workstation policy into deployment enforcement.

## Final comparison provenance

Serving source checks bind to the runner checkout, with dirty source refused before runtime construction and hardware/version queries. Source-tree output is rejected before contract/Git queries. Shared atomic checkpoints and type/step-only failure summaries retain caught errors without raw exception messages; ordinary synthetic outputs/metadata still require publication review. This is not source authentication, a general anonymizer or a filesystem-race/power-loss boundary. [Source checks, failure retention and limits](docs/SERVING-SOURCE-PREFLIGHT.md).

The shared owned-runtime helper refuses overlapping lifecycle calls, preserves logs and retains shielded creation through caller cancellation. Post-kill confirmation now has a 10-second wait bound after the existing 30-second TERM wait; unconfirmed exit retains handles and blocks replacement start. Group disappearance alone is not accepted as reaping. Fourteen mocks and two known disposable CPU children verify this scope; general OS identity/descendants, non-returning/failed factories and hard host loss remain limits. [Ownership scope and tests](docs/OWNED-RUNTIME-LIFECYCLE.md).

Development report/CLI failures now retain type and known phase without raw exception messages. Output inside the source checkout is refused. Shared atomic persistence preserves an existing destination on failed saves, but is not a filesystem-race or power-loss boundary. [Retention and limits](docs/DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts).

Development policy/revision/fingerprint reads also bind to the runner checkout, preventing accidental use of a launch-directory policy. Git environment overrides and malicious source remain outside this consistency check. [Disposable reproduction and limits](docs/DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution).

Development plan validation now runs before metadata/runtime work for direct and CLI callers. Fresh/unknown datasets, unknown variants, malformed/empty lists and duplicates fail without echoing supplied values. The copied plan prevents later caller-list mutation from changing selection; it does not lock files or authenticate data. [Scope and checks](docs/DEVELOPMENT-PLAN-PREFLIGHT.md).

Final source queries use the runner's checkout rather than the launch directory. This prevents accidental attribution to another repository; it does not authenticate source or defend against Git environment overrides. See [source binding and limits](docs/FINAL-QUALITY-PROVENANCE.md#source-checkout-binding).

The [final quality provenance controls](docs/FINAL-QUALITY-PROVENANCE.md) verify cached files against the archived baseline before startup, record runtime/GPU metadata, and require matching before/after artifacts, frozen settings and successful execution. Metadata alone cannot authenticate a model or establish hardware isolation. Historical reports retain their original missing observations; held-out review and inference remain pending.

## Validation errors and stale approval

The [revalidation failure fix](docs/VALIDATION-ERROR-REVOCATION.md) records unexpected evaluator errors as failed validations, clears the previous approval and preserves a sanitised audit event. Promotion requires successful revalidation. Revocation applies after the failed transaction commits; process termination and in-flight cross-replica reservation are separate concerns. The original failed regression is retained; SQLite and isolated PostgreSQL checks remain distinct from real-model acceptance.

## Cancellation during validation

The [evaluation cancellation follow-up](docs/VALIDATION-CANCELLATION.md) attempts one durable failed-validation record before propagating cancellation, tolerates repeated cancellation during that write and preserves a newer replica decision. Storage failure is reported without claiming revocation. Process termination, cancellation outside evaluation and in-flight cross-replica reservation remain separate boundaries.

## Approval invalidation before revalidation

The [cross-replica startup fix](docs/REVALIDATION-START.md) clears any earlier approval in the durable store before calling the evaluator, with a `validate_start` event and generation advance. This supersedes earlier notes that the prior approval remains available throughout evaluation. Clients must read actual generations; initial validation is unchanged. This is not an exclusive evaluation lease and does not change the frozen quality criteria.

## Paired bilingual error diagnostic

The [joint bilingual diagnostic](docs/BILINGUAL-ERROR-ANALYSIS.md#joint-englisharabic-correctness--12-december) applies existing exposed trace validation and strict JSON decoding before aggregation. It excludes raw prompts/outputs and free-form provenance from its output, but preserves declared synthetic IDs/hashes. Fixed inventory checks are workflow guards against accidental fresh-data selection, not authentication or protection against a modified checkout. No release authority or independent label approval is granted.

The [offline exposed-error analysis](docs/BILINGUAL-ERROR-ANALYSIS.md) separates required abstentions from answerable controls and records per-language recoveries/regressions. It reproduces the old Arabic 10/12 total hiding a citation recovery and a required-abstention regression. Strict trace validation is shared with the existing quality comparison; no thresholds or release authorization change. Fresh held-out analysis is unsupported.

## Correlated Kubernetes fixture diagnostics

The [instrumented timeout investigation](docs/KUBERNETES-CORRELATION.md) adds caller IDs, gateway/upstream timing events and filtered capture before owned cluster cleanup. It preserves timeout, retry and continuity criteria and records transport gaps without treating missing evidence as non-receipt. This fixture-only opt-in is separate from production tracing and does not establish that the two earlier timeouts are fixed.

The offline `rehearsal.correlation_audit` now checks isolated totals, request joins and checkpoint consistency with bounded reads and aggregate/digest-only output. It retains a failed historical diagnostic-list comparison and freezes future probe snapshots against late stream cleanup. New CPU CI requires this audit after the successful drill. See the same runbook for exit codes, input limits and reproduction; consistency cannot establish authenticity, quality acceptance or a timeout repair.

Early replacement evaluations already have probe IDs. The retained English failure is a caller-observed TCP ConnectTimeout, not a missing-ID case. Filtered snapshots now run after early stable/candidate/rollback evaluations before the next Pod replacement, preserving evaluator exit status even when capture fails. Synthetic shell tests cover current-Pod retention, redaction and wrong-context refusal. Collection adds timing overhead and does not establish the timeout's underlying cause.

The bounded offline `rehearsal.replacement_audit` now reproduces the early-stage request joins, retained Pod identity changes and fixed fixture allow/block/allow decisions. It rejects inconsistent case inventories, revisions, identities, receipts or truncated traces, emits aggregates and input hashes, and is required by CPU CI after the existing successful drill. It performs no model/service calls or promotion; see the correlation runbook for limits, exit codes and negative tests.

The [held-out review guard](docs/FINAL-QUALITY-PROVENANCE.md#held-out-review-metadata-and-capture-binding) requires typed approval metadata and timezone-aware chronology before final model/evaluator startup. Offline acceptance additionally binds the captured review to the current validated manifest and run start. Synthetic temporary-directory tests demonstrate failure before requests/runtime creation; they never approve repository labels or run held-out inference. Reviewer identity/authenticity and deployment-policy acceptance remain external prerequisites.

The same runbook documents final-attempt failure retention: phase/type-only diagnostics, completed corpus preservation, cancellation propagation, blocking fallback on decision errors and atomic report replacement. Save failures preserve an older destination, which must not be treated as fresh evidence. Temporary-filesystem/mocked-runtime tests cover these paths; they imply no new model measurement, successful worker cleanup, host-loss recovery or independent acceptance.

Authorized final attempts now require a blocked pre-start checkpoint and source recheck before runtime construction. The output must be in an existing directory outside this checkout; use a unique filename per attempt because the checkpoint replaces that destination. Initial save failure blocks startup, while a failed later save can preserve the blocked checkpoint. This is a present-writability check, not a disk reservation, path-race security boundary or guaranteed final save. Review remains pending and unchanged.

The [per-request generation gate](docs/FINAL-QUALITY-PROVENANCE.md#per-request-generation-observations) now requires consistent token usage, frozen request settings, context reservation and supported finish reasons for the full final comparison. Aggregate profiles separate languages/variants and report stop/length counts without adding a stop-only quality threshold. Captured settings/usage are snapshots; missing old telemetry is never backfilled. This is metadata consistency, not worker authentication, semantic acceptance or serving deployment enforcement.

The [baseline prompt guard](docs/FINAL-QUALITY-PROVENANCE.md#comparison-baseline-prompt-identity) now checks current comparison rules against the original archive and binds the captured reference during replay. A changed baseline blocks before source queries/checkpoint/runtime work. Current rules match; the old suite lacks the newly required explicit reference capture. This is workflow consistency, not proof of measurement authenticity or independent review; frozen prompts/policy/corpora and pending inference remain unchanged.

The [evidence index](docs/EVIDENCE-INDEX.md) now links a permanently retained synthetic Kubernetes archive with its original verified ZIP checksum. The exporter allowlists trace fields rather than archiving raw container logs; the retained workload is a disposable CI fixture, not a private deployment trace. Archive path inventory and searched authorization markers were checked before retention. Checksums establish byte identity, not authenticity, an independent security audit or enterprise acceptance.

The [owned-worker trace](docs/WORKER-SEMAPHORE-TRACE-2026-12-11.md) publishes resource-name hashes, process aliases and module/function/line stacks only; raw event/startup logs stay private. Its opt-in hook is restricted to newly owned diagnostic children via their environment, calls original operations and changes no installed package or warning filter. Observation failures can be missed, and hashes are consistency records rather than independent attestation. Do not add this instrumentation to existing services.

## Persisted canary configuration

The [readiness helper](docs/READINESS-PROBE-FAILURES.md) logs an exception class or fixed invalid-type warning rather than raw callback errors/return values. Synthetic tests verify injected private detail stays out of those warnings and HTTP bodies. This is not a general log anonymizer, backend authentication or resource-isolation boundary; task cancellation and other BaseException signals remain distinct from unready.

The [restart guard](docs/CANARY-RESTART-CONSISTENCY.md) refuses a missing persisted canary rather than accepting inconsistent backend/state references. Existing fingerprint, identity and generation checks remain separate controls. The fixed error contains no candidate name or credential; rejected initialization changes no persisted release state. This is configuration consistency, not backend attestation, authorization replacement or real-model staging acceptance.
