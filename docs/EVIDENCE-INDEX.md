# Evidence and release-gate index

[Backup publication portability](BACKUP-PUBLICATION-PORTABILITY.md), [source/preservation ledger](../evidence/backup-portability-provenance-2026-12-21.json), [native file-flush probe](../evidence/backup-fsync-native-2026-12-21.json), and [parent durable-intent CI](../evidence/durable-replay-intent-ci-50785377635.json) retain the two old Windows errors and explicit capability limits. Functional Windows copy and hashing pass; directory persistence, ACLs and real native symlink acceptance remain separate.

[Durable primary replay intent](DURABLE-EVIDENCE-CHECKS.md), [source/preservation ledger](../evidence/durable-replay-intent-provenance-2026-12-21.json), and [prior readiness CI](../evidence/basic-readiness-ci-50761680045.json) distinguish three parent failures, retained development failures and final 92-test native success. Nineteen new controls close the tested default reconstruction/dual-revocation-write gap; model, storage-failure-domain and staging acceptance remain pending.

[Basic readiness consistency](READINESS-PROBE-FAILURES.md#basic-gateway-readiness--21-december-2026), [source/preservation ledger](../evidence/basic-readiness-provenance-2026-12-21.json) and [prior delivery-fix CI](../evidence/delivery-deadline-ci-50759285317.json) retain five parent subtest failures and six new controls. These are callback/ASGI fixtures, not real model readiness, recovery or independent quality acceptance.

[Bounded stream-delivery evidence](STREAM-DELIVERY-DEADLINE.md): two retained parent failures, five final delivery controls and 81 related Windows checks (one SDK skip). [Source/preservation ledger](../evidence/delivery-deadline-provenance-2026-12-21.json), [parent CI](../evidence/startup-pipe-ci-50755040071.json), [current capability/backlog classification](DEVELOPMENT-STATUS.md). Current publication CI belongs to draft PR #19; no new model or staging acceptance.

## Software verification checkpoint — 16 December 2026

Source `15a5605a99dfdb29ab2bc520df9bd673590b1fb9`, tested merge `bb9aaf3453efd908d42eaaa95d4edbb4bb102ba8`: engineering, PostgreSQL and CPU CI passed 803 tests each, skips 4/4/7, coverage 77%. [Complete aggregate](../evidence/failure-path-audits-ci-49735454895.json) binds the actual reports and three separate audit steps. Its successful rehearsal does not demonstrate scheduling after an actual new failure. [Archived preceding failure](FAILED-REHEARSAL-AUDITS.md) remains blocked and unresolved. No independent/model/staging acceptance follows from these passes.

Historical worker restarts recorded correct post-outage answers but omitted baseline correctness; they cannot meet the newer criterion retrospectively. [Field inventory and limits](RECOVERY-CORRECTNESS.md). Model-quality results and the final held-out pause are unchanged.

[Upstream stream contract/commands](UPSTREAM-STREAM-CONTRACT.md) · [original adapter observations](../evidence/stream-contract-baseline-2026-12-14.json) · [corrected observations](../evidence/stream-contract-candidate-2026-12-14.json) · [source/test/preservation ledger](../evidence/stream-contract-provenance-2026-12-14.json). This is protocol evidence, not bilingual model scoring. [Previous process-approval CI](../evidence/process-approval-ci-49288695500.json) retains its original revision identity.

[Process-owned approval contract/commands](PROCESS-OWNED-APPROVALS.md) · [exact local process/fork observations](../evidence/process-approval-observations-2026-12-14.json) · [source/test/preservation ledger](../evidence/process-approval-provenance-2026-12-14.json). The opt-in scope blocks the retained dual-write candidate-reuse case; persistent/default behavior is unchanged. [Previous local-fence CI](../evidence/local-evidence-fence-ci-49284694697.json) keeps its original source identity.

[Local evidence-fence contract/commands](LOCAL-EVIDENCE-FENCE.md) · [exact fresh-process outcomes](../evidence/local-evidence-fence-processes-2026-12-14.json) · [source/test/preservation ledger](../evidence/local-evidence-fence-provenance-2026-12-14.json). Conditional hold works; simultaneous write failure remains unprotected. [Prior network workflow](../evidence/network-counter-workflows-49279911350.json) and [counter inputs/replay](../evidence/network-counter-ci-49279911439.json) are retained with original source identities.

[Network counter procedure and limits](NETWORK-COUNTER-DIAGNOSTICS.md) · [sanitized local sample](../evidence/network-counter-local-2026-12-14.json) · [source/test/preservation ledger](../evidence/network-counter-provenance-2026-12-14.json) · [retained previous manifest CI](../evidence/offline-worker-manifest-ci-49276232967.json). This adds diagnostic evidence; it does not repair the archived TCP failure or establish model/staging recovery.

[Offline worker manifest, profile enforcement and commands](OFFLINE-WORKER-MANIFEST.md) · [source/test and preservation ledger](../evidence/offline-worker-manifest-2026-12-14.json) · [retained previous response-identity CI](../evidence/worker-identity-ci-49273092888.json). Staged byte verification and request-setting refusal are separate from actual loaded-worker attestation and bilingual acceptance.

[Worker declaration consistency and commands](WORKER-IDENTITY-CONSISTENCY.md) · [synthetic local results and preservation ledger](../evidence/worker-identity-consistency-2026-12-14.json). Response pins cover readiness, tokenization and generation, and changed pins revoke protocol approval. This is not loaded-artifact attestation or new real-model quality/recovery evidence.

[Frozen evidence admission and commands](FROZEN-RELEASE-ADMISSION.md), [actual pending-review/missing-requirement refusals](../evidence/frozen-admission-refusal-2026-12-14.json), [source/test/preservation ledger](../evidence/frozen-admission-provenance-2026-12-14.json), and [retained previous PostgreSQL revocation aggregate](../evidence/postgres-evidence-revocation-49260390952.json). Positive admission tests are checker protocol stubs; no actual review, final inference or production acceptance is claimed.

[Release evidence binding, circuit and commands](RELEASE-EVIDENCE-BINDING.md), [observed synthetic API trace](../evidence/release-evidence-native-2026-12-14.json) and [source/test/preservation ledger](../evidence/release-evidence-provenance-2026-12-14.json). Stale legacy approval is blocked; fresh validation/promotion and explicit rollback are synthetic control results, not frozen-model or production acceptance. Dedicated PostgreSQL transaction results and skips are tracked in draft PR #19.

[Synthetic document journey and commands](SYNTHETIC-DOCUMENT-JOURNEY.md), [opaque English/Arabic request traces](../evidence/document-journey-trace-2026-12-14.json) and [source/test/preservation ledger](../evidence/document-journey-provenance-2026-12-14.json). One fixture case per language, two in-process gateway calls, simulated separate reviewers; zero actual human/model acceptance. Private SQLite files remain outside Git.

[Explicit known-task API and limitations](KNOWN-TASK-CONTRACT.md); [source/test/preservation evidence](../evidence/known-task-contract-2026-12-14.json). Synthetic application selection, authorization, clarification and pipeline checks are separate from model-quality and independent acceptance. No new real-model serving/recovery result follows.

The [CPU-only external watchdog/WSL bridge](EXTERNAL-WATCHDOG-BRIDGE.md) adds a caller-pinned owned observer, same-snapshot physical/commit checks, bounded strict private RPC, cooperative helper lease and conservative cleanup/overlap receipts. The native cross-OS preflight remains **failed at preparation**, with confirmed cleanup and no workload release. The [fixed descendant scenario](CPU-DESCENDANT-SCENARIO.md) is now implemented and locally checked; actual delegated containment/abort and model startup acceptance remain pending.

The [owned workload containment primitive](WORKLOAD-CONTAINMENT.md) adds paused new-child handshakes, scoped process cleanup, outside-checkout persistent claims and wait/empty-scope receipts. Twenty tests separate simulated cgroup files from two native CPU handshakes; the native read-only WSL delegation check refused startup before any write. External host watchdog/bridge, actual delegated containment and real-model supervision remain pending. [Bounded experiment proposal](BOUNDED-STARTUP-EXPERIMENT.md); no execution authorization follows.

The [candidate capability matrix and prioritized gaps](CANDIDATE-CAPABILITY-MATRIX.md) reconcile main/PRs #3/#4/#12/#19 at exact revisions, retain PR #12's failed prompt experiment and distinguish current read-only capacity points from startup acceptance. No older branch was merged and the frozen candidate/quality inputs remain unchanged.

The [PostgreSQL audit-fault observation](POSTGRES-ROLLBACK-AUDIT-FAULT.md#retained-observation--12-december-2026) is now retained as exact Git-tracked ZIP/JSONL bytes plus source/run provenance. The 12 December dedicated command passed two tests without skips on PostgreSQL 16.16 over TLS. Offline byte/aggregate replay adds no database run, real-model score, service-recovery measurement or acceptance result.

The [dedicated PostgreSQL rollback audit-fault fixture](POSTGRES-ROLLBACK-AUDIT-FAULT.md) adds a separate new loopback CI database, guarded target/empty-schema checks and the actual adapter exception/reopen/retry sequence. Generic full-suite jobs skip this integration; the dedicated CI step must execute it separately. No local database or runtime behavior changes, real-model rollback or service-recovery acceptance follow.

The [rollback audit-write fault control](ROLLBACK-AUDIT-ATOMICITY.md) verifies that a rejected rollback event preserves active/previous revisions, approval, live canary, generation and history across reopening. Removing the owned synthetic fault permits exactly one persisted rollback to the intended previous revision; stale retries remain blocked. Existing behavior passes without runtime changes. This is disposable SQLite evidence, not PostgreSQL fault injection or service recovery.

The [12 December connection-failure analysis](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md) retains a CPU Kubernetes run with 85/86 completed requests and 42/43 correct pairs. One Arabic TCP connection timed out; route/Pod snapshots stayed unchanged and the checkpoint remained complete. The unchanged continuity assertion correctly failed. No timeout repair, language-specific cause, real-model result or staging acceptance is established.

This portfolio demonstrates a private-inference gateway and the engineering controls around it. **Overall quality release is blocked; production acceptance is not established.** Final held-out label review and inference remain pending at the owner's request. No private staging environment is available. Passing CI or deterministic fixtures cannot close those gates.

The [acceptance handoff](ACCEPTANCE-HANDOFF.md) brings together every gate in the latest retained failed-startup decision, unchanged candidate criteria and existing-environment/access dependencies. Generic console smoke reports and their illustrative minimums cannot replace the frozen independent-quality process.

The [engineering case study](ENGINEERING-CASE-STUDY.md) is a narrative guide to the existing measured findings and open gates. It adds no new experiment or acceptance result.

## What was measured

A [generated development review packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md) makes the 18 synthetic pairs inspectable with separate author keys and blank reviewer fields. [Hash-bound rendering/escaping checks](../evidence/development-review-provenance-2026-12-12.json) confirm text generation and unchanged source data only. No actual owner/independent review, model score or approval was recorded.

The [separate development stress pack](BILINGUAL-DEVELOPMENT-STRESS.md) contains 18 assistant-authored synthetic pairs, balanced annotated citation positions and required/answerable abstention controls. [Structural/shortcut report](../evidence/development-stress-coverage-2026-12-12.json) and [provenance](../evidence/development-stress-provenance-2026-12-12.json) record 180 deterministic predictions and zero model calls. Labels lack owner/independent review; this adds no model score or acceptance gate.

The [offline repeat comparison](WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december) separately checks recorded metadata and outputs: 13 settings, seven model/tokenizer fingerprints and 120/120 retained positions match, while Git/source differences and missing historical runtime dimensions stay explicit. [Report](../evidence/quality-repeat-comparison-2026-12-12.json) and [source/replay ledger](../evidence/quality-repeat-provenance-2026-12-12.json) add no new model call, independent sample or performance/cost claim.

The [readiness callback controls](READINESS-PROBE-FAILURES.md) reproduce a guard-terminating exception and a truthy non-boolean canary probe, then verify unready stops, subsequent-rollout supervision and cancellation. Five targeted controls and 445-test local regression are software/ASGI evidence; no model or recovery latency was measured. [Source/failure/preservation ledger](../evidence/readiness-guard-failures-2026-12-12.json).

The [joint English–Arabic replay](BILINGUAL-ERROR-ANALYSIS.md#joint-englisharabic-correctness--12-december) shows why the old holdout's unchanged 10/12 jointly correct pairs still hide one recovered citation and one regressed abstention. Challenge joint correctness is baseline 5/9 versus frozen candidate 9/9. [Report](../evidence/bilingual-pair-analysis-2026-12-12.json) and [provenance](../evidence/bilingual-pair-provenance-2026-12-12.json) re-aggregate existing outputs only: 30 annotated pairs, zero new model requests, no semantic adjudication or new gate.

The [canary restart consistency fix](CANARY-RESTART-CONSISTENCY.md) rejects configuration missing a persisted live/expired candidate. Four disposable SQLite controls retain two pre-fix failures, matching reopen and explicit-stop removal behavior; rejected initialization leaves state/history/inventory unchanged. This is software restart consistency, not measured service recovery. [Source/evidence ledger](../evidence/canary-restart-consistency-2026-12-12.json).

The [dataset input validation fix](BILINGUAL-ERROR-ANALYSIS.md#strict-dataset-decoding-before-scoring--12-december) retains synthetic pre-fix failures, six passing controls and 430-test regression. [Source/replay ledger](../evidence/dataset-json-boundary-2026-12-12.json) verifies unchanged exposed scoring, 62 historical artifacts and four frozen inputs. This is parser evidence, not new inference, independent labels or a passing release gate.

The [task-routing audit](BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december) retains 30/30 exposed cue/category matches per language and 3/8 on author-defined stress cases. These static diagnostics are not model scores or deployment prevalence. [Report](../evidence/routing-cue-analysis-2026-12-12.json) and [provenance](../evidence/routing-cue-provenance-2026-12-12.json) bind the current evaluator shape, exposed data and unchanged prompt rules; zero model requests were made.

The [CPU-owner lifecycle cases](WINDOWS-HOST-MONITOR.md#owned-timer-cleanup-fixtures--12-december) confirmed native Windows wait handling for a guarded active timer and an already-exited timer. Eleven fake-handle controls separately test cleanup failures/interruption and prevent uncertain cleanup from being labelled complete. Local regression ran 416 tests with one dependency skip. No real-model abort or service-recovery acceptance follows from these CPU fixtures.

The [v2 freshness signal](WINDOWS-HOST-MONITOR.md#windows-freshness-fixtures--12-december) held after the owned observer exited despite still-fresh bytes, and a separate alive observer held under a synthetic short age bound. A separate coordinator aborted only its fixed CPU timer. Twenty-seven monitor/guard controls and 405-test regression are separate from these native Windows/CPU fixtures. No model budget, GPU startup, service recovery or staging acceptance was established.

The [Windows memory journal](WINDOWS-HOST-MONITOR.md) retained 20 native observations, reported an intentionally high synthetic floor and preserved three samples after terminating only its newly owned observer. Twelve CPU/fake-native tests and 390-test local regression are separate. These are monitor evidence, not a WSL-restart, model-budget, inference or service-recovery acceptance result.

The [host-event follow-up](WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up) retained sanitised Windows event fields and three later memory-counter points. Event 2004 shows 99.79% commit usage and 254.168 MiB remaining; no restart mechanism, leak or model-attributable footprint is established. Six CPU controls and the native OS records are separate. No model workload or setting changed.

The latest [instrumented startup interruption](WORKSTATION-INTERRUPTION-2026-12-11.md) captured one successful granule, then lost harness finalization during an unexplained WSL restart. A separate torch allocation warning is retained without causal attribution. The existing CPU dashboard was manually restored using its unchanged checkout/database; four release tables matched. No RTO, readiness, quality or recovery acceptance was established. Further GPU startup is pending workstation investigation.

The [conditional profile follow-up](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md#conditional-profile-follow-up) queried RDMA/FABRIC attributes, both false, then created/released one 2 MiB granule. The selected no-export profile matched the prior zero-flag control; no RDMA-on hardware path or model pressure was tested. Eight CPU controls are separate. The OOM and release block remain unresolved.

The [one-granule allocation control](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) succeeded once at 2 MiB and released the handle, with no mapping or model. Six CPU controls are separate. This narrows basic native API behavior; it does not reproduce cache pressure, explain the model-startup OOM or change the blocked release.

The [paired diagnostic JSON checks](BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary) reject ambiguous/non-finite input and sanitise read errors while retaining the existing exposed bilingual analysis. These are synthetic/parser checks; they add no model quality or release acceptance.

The [report storage-parent tests](FINAL-QUALITY-PROVENANCE.md#report-storage-parent-and-symlink-boundary) reproduce and fix four shared/final checker subcases involving in-checkout file symlinks. Safe external-storage controls remain valid. These are native temporary POSIX filesystem checks, not model, Windows junction or independent security acceptance.

The [query-only CUDA capability probe](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#query-only-cuda-capability-observation) reports current VMM support and 2 MiB granularity for a specified profile. One real query and four CPU fake-driver controls are recorded separately. It performs no allocation or startup retry and leaves the earlier OOM/release block unresolved.

The [final progress-retention tests](FINAL-QUALITY-PROVENANCE.md#completed-evaluation-progress-checkpoints) show completed variant/corpus runs saved before later work, blocked intermediate evidence and correct stopping/cancellation on persistence failures. Four pre-fix mock failures remain recorded. No final held-out, model, load or recovery measurement occurred.

The [quality JSON boundary checks](FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries) reproduce permissive duplicate/non-finite decoding and private-path error output, then reject/sanitise those inputs in both direct quality CLIs. Valid failing controls remain blocked. This is synthetic parser/software evidence, not a new model score or demonstrated promotion bypass.

The [exposed-data shortcut check](BILINGUAL-ERROR-ANALYSIS.md#prompt-only-shortcuts-on-exposed-data--11-december) measures five prompt-only rules across 60 exposed case IDs. Always-abstain passes all required abstentions but fails all answerable controls; first-source selection earns partial citation credit. These 300 deterministic predictions are zero new model requests and establish no independent acceptance.

The [offline startup-path inspection](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#offline-allocation-path-inspection) compares the retained traceback with post-event source hashes. It locates the reported error at the installed built-in allocation retry, with explicit identity/causality limits. No new GPU or model measurement was made.

**Earlier complete startup-failure report:** [source `9cb5699` failed during cache allocation before readiness](WORKSTATION-STARTUP-FAILURE-2026-12-11.md), despite nominal headroom. Zero new quality/load/restart results; raw failure, pre/postflight and blocked decision are retained. The later interruption is separate. Successful results below remain historical, not current-revision readiness acceptance.

The [profile-boundary failure ledger](GPU-TELEMETRY-LIFECYCLE.md#profile-boundary-failure-handling) is separate mocked evidence for stopping later work and preserving error/cancellation causes. It adds no model quality, GPU snapshot, load or recovery measurements and leaves release blocked.

The [telemetry helper lifecycle ledger](GPU-TELEMETRY-LIFECYCLE.md) separates mock/CPU cleanup tests, retained failed implementation work and one read-only shared-device point snapshot. The snapshot is not attributable model memory or a load-window peak, and no new inference or service recovery was exercised.

The [GPU inventory smoke result](SERVING-SOURCE-PREFLIGHT.md#post-start-gpu-discovery) is a separate read-only metadata observation: one valid physical device, no UUID retained and zero model requests. Its bounded-helper/owned-worker failure tests are CPU/mock evidence. It does not add GPU serving, quality, memory or recovery measurements.

For one-command offline verification, run `python -m rehearsal.workstation_audit`; see the [audit guide](WORKSTATION-EVIDENCE-AUDIT.md). Expected exit 1 means verified/blocked, not release approval. CI retains its compact ledger alongside the original evidence; no model calls or fresh quality samples are added.

The [completion/finalization consistency check](FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency) has a [versioned offline replay](../evidence/execution-envelope-replay-2026-12-11.json). The dated GPU report's execution gate now fails for missing final-envelope fields; every other gate and the overall block are unchanged. Original measurements and original decisions remain preserved. This is a stricter metadata check, not new quality or recovery evidence.

The [held-out copy safeguard](FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) has separate [synthetic regression evidence](../evidence/heldout-dataset-identity-2026-12-11.json): retained pre-fix mocked-request failures and post-fix software checks. It adds no model quality, serving or recovery measurement; final held-out review/inference remains pending.

The [11 December real-GPU repeat](WORKSTATION-REPEAT-2026-12-11.md) measured source `7c8e6c993227b6029a39aabfe42b0c3336c26254`; its 120 exposed quality outputs exactly match the original run. New serving/restart observations remain separate from December 7 timings and CPU/Kubernetes fixtures. Repeating the same cases adds no independent quality examples. Overall release is still blocked.

| Evidence class | Observation | Original source and limits |
| --- | --- | --- |
| Real-model GPU repeat, 11 December — quality | 120/120 completed; baseline challenge EN 8/9, AR 5/9; frozen candidate 9/9 each. All output strings/flags match December 7; unsafe old Arabic abstention regression remains. | [New raw report](../evidence/workstation-serving-2026-12-11.json), [paired diagnostic](../evidence/workstation-quality-errors-2026-12-11.json), [provenance](../evidence/workstation-provenance-2026-12-11.json). Same exposed 30 pairs, not fresh held-out review or acceptance. |
| Real-model GPU repeat, 11 December — load | 120/120 measured requests plus 12 warmups; candidate p95 169.612/301.288 ms and throughput 7.900/8.457 requests/s at concurrency 1/2. | [Profile table and limits](WORKSTATION-REPEAT-2026-12-11.md#serving-observations). Fixed-order short workload on a shared workstation; no cross-date optimization, production SLO or cost claim. |
| Real-model GPU repeat, 11 December — worker restart | Exact inference returned after 27.9569/25.0660 s, gateway alive, both local ≤60 s objectives met. Peak sampled load memory 8,958 MiB. | [Recovery/cleanup scope](WORKSTATION-REPEAT-2026-12-11.md#recovery-cleanup-and-preserved-service), [postflight](../evidence/workstation-postflight-2026-12-11.json). Three semaphore warnings unresolved; not gateway/database/full-service recovery or proof of all-resource cleanup. |
| Real-model GPU, synthetic quality | Task-routed baseline challenge EN 8/9, AR 5/9; frozen `bilingual-fewshot-v1` EN 9/9, AR 9/9. Old exposed holdout EN 11/12→12/12, AR 10/12→10/12, hiding a new unsafe Arabic abstention regression. | [Raw workstation suite](../evidence/quality-serving-recovery.json), source `8355e6889fd921fc8b55f594fbed9f34e282b1b4`. Qwen2.5-3B-Instruct-AWQ, pinned weights, vLLM 0.34.0, RTX 3080 10 GiB. Small exposed sets with evaluator-supplied task categories; not independent document acceptance. |
| Real-model GPU, synthetic load | Four profiles completed 120/120 requests. Candidate completion p95 276.600/481.136 ms and throughput 5.478/7.189 requests/s at concurrency 1/2. Baseline p95 208.261/317.680 ms. | Same workstation suite/settings. Repeated known questions; distinct from its 120 quality-evaluation requests. Longer candidate prompts incurred a performance cost. No production SLO or cost advantage is demonstrated. |
| Owned inference-process restart | Successful inference returned after 25.6624/26.1293 s from observed unready; temporary gateway stayed alive. Sampled device peak 8,227 MiB. | Same workstation suite. Device memory includes other applications. Not gateway, database or full-service recovery. |
| Caller-directed gateway standby, CPU fixtures | SQLite and PostgreSQL each completed 26/28 application attempts, retaining the deliberately failed probe and interrupted stream. First exact standby: 0.0233 s locally / 0.0634 s in PostgreSQL CI. | [Gateway report and limits](GATEWAY-CRASH-REHEARSAL.md), [PostgreSQL aggregate](../evidence/gateway-fault-postgres-ci-2026-12-07.json) and [provenance](../evidence/gateway-fault-postgres-ci-2026-12-07.provenance.json). CI source `b266fb1`, merge `527acc17613e223586c072095fd014825ceda69b`. Known warm peer explicitly selected; no ingress failover or zero-downtime claim. These two environments are not a matched timing comparison. |
| Disposable PostgreSQL restore, CPU fixtures | 12 tables, four sequences and 11 rows verified; restore 0.1387 s, total verifier 1.0528 s. Corruption/refusal controls passed. | [Restore report](../evidence/postgres-restore-ci-2026-12-07.json), [provenance](../evidence/postgres-restore-ci-2026-12-07.provenance.json) and [limits](POSTGRES-RESTORE-REHEARSAL.md). CI source `b839203`, merge `164977a2789f04dc0243d9570bd117f179e5b302`. Tiny same-host fixture; not off-host/PITR, database failover or full-service recovery. |
| Kubernetes protocol fixtures and offline audits | Retained run 48501783652 has 24/24 request joins in each of stable/candidate/rollback and allow/block/allow decisions. Separate isolated window: 92/92 requests, full checkpoint agreement. | [Permanent synthetic archive](../evidence/kubernetes-replacement-capture-48501783652.zip), [replay](../evidence/replacement-audit-48501783652.json), [provenance](../evidence/replacement-audit-48501783652.provenance.json). Measured source `ef92311`, merge `56250141cd88549768cd383416b2ae2c5f0596e6`. Known fixtures; isolated probes repeat two cases, not 46 independent quality samples or GPU inference. |
| Software controls | Frozen-review validation, captured-review binding, generation fencing, cancellation/error revocation, atomic report retention and blocked pre-start checkpoint. | [Final-run controls](FINAL-QUALITY-PROVENANCE.md), [release startup fencing](REVALIDATION-START.md), [cancellation](VALIDATION-CANCELLATION.md), [error revocation](VALIDATION-ERROR-REVOCATION.md). Mocked runtimes, temporary files and disposable databases validate behavior; they do not supply model-quality or private-staging evidence. |

## Release decision and open gates

The [semaphore-warning follow-up](SEMAPHORE-WARNING-2026-12-11.md) is a separate real CPU-child counterexample plus read-only installed-source/namespace inspection. One warning occurred with automatic disappearance of the known fixture name and zero visible entries before/after. The actual vLLM cause and original resource identities remain unknown; all original GPU warnings and release blocks stay retained.

The [new repeat decision](../evidence/workstation-quality-decision-2026-12-11.json) is also exit **1 / block**. [Its complete gate ledger](WORKSTATION-REPEAT-2026-12-11.md#release-ledger) distinguishes actual matching pre/postflight model/runtime observations from missing final-run envelope fields in this serving report. No sidecar or review is backfilled to force acceptance. Older snapshots below stay unchanged.

The [post-kill confirmation checks](OWNED-RUNTIME-LIFECYCLE.md#confirming-exit-after-escalation) add three mock cases for 30/10-second await bounds, unconfirmed-exit retention and group-disappearance races, plus a second real disposable CPU child that ignores TERM and exits by KILL. Fixture-only short waits exercise escalation; they are not inference-recovery timing or production RTO evidence.

The [cancelled-creation adoption check](OWNED-RUNTIME-LIFECYCLE.md#cancellation-before-handle-delivery) adds four mock cases and one separate real disposable CPU-child cleanup fixture to the earlier lifecycle tests. It verifies adoption when a handle eventually returns; it adds no GPU/inference-recovery result and does not close failed/non-returning factory or enterprise acceptance dependencies.

The [serving failure-retention tests](SERVING-SOURCE-PREFLIGHT.md#retaining-serving-failures-and-partial-results) first reproduced masked startup errors, then verify atomic progress and primary/nested cleanup failure records. Pipeline metrics/timings are fabricated fixtures, not new serving/recovery evidence. Original scores and releases remain unchanged.

The [serving source-preflight reproduction](SERVING-SOURCE-PREFLIGHT.md) demonstrates wrong-launch-directory attribution using disposable Git and mocked startup. It adds no fresh serving/recovery evidence or claim of error in original GPU reports.

The [owned-runtime lifecycle reproduction](OWNED-RUNTIME-LIFECYCLE.md) demonstrates duplicate-start handle replacement with mocks and verifies refusal/log preservation afterward. No real process leak is claimed in archived GPU runs, and no new recovery timing is added.

The [development failure-retention reproduction](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts) uses injected startup/cleanup/save failures with no model. It first showed masked errors and now retains separate phases and atomic checkpoints; shared final-writer checks remain required. Archived GPU scores and decisions are unchanged.

The [development attribution reproduction](DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution) demonstrates a launch-directory defect with disposable Git repositories and mocked inference, then verifies the fix. No archived GPU report is rewritten or claimed to have exhibited that defect.

The [development plan preflight](DEVELOPMENT-PLAN-PREFLIGHT.md) rejects invalid/repeated or fresh-corpus selections before metadata or model startup, using mocked checks only. It adds no quality measurement or final-run approval.

The [source checkout binding](FINAL-QUALITY-PROVENANCE.md#source-checkout-binding) uses disposable Git and mocked-runner checks, not fresh model measurements. Existing historical replay snapshots are unchanged.

The current offline compiler replay of the original workstation suite returns exit **1 / block**. The [baseline-prompt replay](../evidence/quality-baseline-prompt-replay.json) and [checksums](../evidence/quality-baseline-prompt-replay.provenance.json) show current baseline agreement but missing explicit startup-reference capture. The [generation replay](../evidence/quality-generation-replay.json), [review-binding replay](../evidence/quality-review-binding-replay.json) and [original decision](../evidence/quality-release-decision.json) remain historical snapshots of their compilers. None is a fresh held-out run.

| Gate or acceptance boundary | Finding |
| --- | --- |
| Exposed challenge, frozen candidate | Pass: 9/9 each language, required citations/abstentions correct, no challenge regressions. Exposed regression evidence only. |
| Fresh held-out v2 | Pending independent review and final inference; never substitute exposed development successors. Exact corpus SHA-256 `e3e7b739df6ee42522704f35221ee50c33497078047bdbbc95ccc2858776bbfa`. |
| Captured approved review | Pending/failed in archived replay: actual checked-in review remains pending; no historic approval is invented. |
| Comparison baseline prompt identity | Current `task-routed` digest matches all three original reports. Archived replay lacks the new explicit startup-reference capture, so this gate fails without inventing a past capture. No prompt drift is observed. |
| Baseline artifact and runtime before/after provenance | Failed on archived replay because required observations were not recorded. This is missing evidence, not a newly observed weight or hardware mismatch. |
| Per-request generation observations | Failed on archived replay: 36 required challenge rows have no captured settings/usage/finish metadata and two required held-out runs are missing. Unobserved telemetry is not an observed token-budget violation; no old data is backfilled. |
| Inference settings / original source-integrity assertion / original execution completion | Pass in archived replay. These describe that original exposed-data run, not completion of the final held-out comparison. |
| Fixture block, promotion, persistence and rollback | Demonstrated within disposable CPU/model aliases and shared-state fixtures. Intended-deployment enforcement and real-model canary/rollback remain pending. |
| Full service recovery / enterprise acceptance | Pending: ingress, node/zone/database availability, representative/off-host restore, sustained workload SLOs and named application/platform/operations acceptance. |
| Private-versus-managed cost | Not established. A matched workload, attributable charges and explicit assumptions are required. |

The frozen quality criteria remain challenge ≥8/9 per language with every citation/abstention correct and no challenge regressions; fresh held-out ≥27/30 per language with all 10 citations and 10 abstentions correct. Every baseline/candidate request must complete. No threshold was lowered.

[Frozen policy](../evaluation/workstation-quality-policy-v1.json) · [Candidate freeze](../evaluation/candidate-freeze-v1.json) · [Actual pending review manifest](../evaluation/heldout-review-v2.json).

## Retained failures matter

- The frozen candidate's old Arabic holdout total stays 10/12 while citation matches improve 3/4→4/4 and required abstentions regress 2/2→1/2. [Paired error categories and coverage weaknesses](BILINGUAL-ERROR-ANALYSIS.md).
- `procurement-bilingual` and `bilingual-fields-v3-dev` were unsuccessful. Later exposed-data successors do not replace the frozen v1 contract. [Abstention experiment](ARABIC-ABSTENTION-DEVELOPMENT-2026-12-07.md) and [quantity experiments](ARABIC-QUANTITY-DEVELOPMENT-2026-12-07.md).
- Early Kubernetes runs timed out in English and Arabic; another failed before the isolated audit. Later passing runs do not prove repair. The retained English evaluator diagnostic is a caller TCP `ConnectTimeout` at about 5,005 ms; missing removed-Pod traces do not prove non-receipt. [Original failures](CI-CONTINUITY-FAILURE-2026-12-07.md), [corrected diagnosis, capture gaps and stricter failed historical audit](KUBERNETES-CORRELATION.md).

## Reproduce without a model or cluster

Use the project's installed Python environment and a fresh extraction directory. This archive is now in Git, independent of temporary Actions retention. Its 108 entries total 4,007,718 uncompressed bytes; SHA-256 is the original verified CI ZIP digest. The collection contains synthetic reports, Pod identity and filtered events, not a private deployment trace.

```bash
(
set -e
python -c "from pathlib import Path; from hashlib import sha256; p=Path('evidence/kubernetes-replacement-capture-48501783652.zip'); h=sha256(p.read_bytes()).hexdigest(); print(h); raise SystemExit(h != '6d656310aa1a97fbfb04efbe43a8b51f53fa7cb75ffbcbac4e707464fed55158')"
python -m zipfile -e evidence/kubernetes-replacement-capture-48501783652.zip /tmp/private-inference-evidence-48501783652
python -m rehearsal.replacement_audit /tmp/private-inference-evidence-48501783652
python -m rehearsal.correlation_audit /tmp/private-inference-evidence-48501783652
)
```

Both audits should exit 0. They verify consistency and checksums, not authenticity or independent acceptance. Separately:

```bash
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block; this replays existing synthetic outputs, not inference.
```

Do not run the future-only final-model command until actual label review and explicit authorization to resume. [Environment/access prerequisites for staging](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

## Software verification is revision-specific

A dated implementation snapshot is source `dd5d3f7c3b4349858f4fd7171d89c0b737b10c47`, PR merge `b79f3a57d424644559bdf900891a6ac89fd4f367`: 242 local tests ran, 241 passed, one isolated-PostgreSQL test skipped. Its [engineering](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48516351413), [PostgreSQL](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48516351487) and [CPU Kubernetes](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48516351433) workflows passed. This is a historical snapshot, not the latest implementation count, a live badge or a production-readiness claim. The [draft PR](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) tracks subsequent implementation/head checks; [verification history](LOCAL-VERIFICATION.md) keeps earlier counts tied to their revisions. The dashboard screenshot in the README is historical synthetic UI evidence.

The later [instrumented owned-GPU trace](WORKER-SEMAPHORE-TRACE-2026-12-11.md) correlates one warning with the model-loading `tqdm` lock and observes its tracker unlink returning with the name absent. The executor lock unregisters separately. This narrows the creation/cleanup path for one new run, without reconstructing the original warning identities or explaining omitted finalization. Zero inference requests; quality/release findings unchanged.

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

[Historical replay classification](REPLAY-OUTCOME-CLASSIFICATION.md) distinguishes reproduced baseline failures (exit 1 with the pinned test result) from invalid/stale setup (exit 2). The historical replay artifact is preserved; neither result authorizes release.

[Quality-summary validation](QUALITY-SUMMARY-VALIDATION.md) now requires integer language counts and positive quality minima; equivalent decimal representations match without losing significant precision. This does not change frozen final criteria or establish independent quality acceptance.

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


[17 December acceptance checkpoint](ACCEPTANCE-CHECKPOINT-2026-12-17.md) consolidates source `2d7710f49375ff9969f697fa324e88690434eaf0`: three passing 990-test CI suites, exact skips and read-only gate replays. Internal historical consistency is verified while release remains blocked. Review stays 0/30 and final inference paused; no new model/serving/recovery acceptance is claimed.


[Retained switchback failure and pre-cleanup diagnostics](SWITCHBACK-FAILURE-CAPTURE.md) preserve the 17 December English ConnectTimeout as a blocking offline replay. Only failed/blocked owned CPU stages add filtered snapshots and fixed held-stream markers; original results and thresholds remain. No network-cause fix, model acceptance or live staging is claimed.


[Bounded diagnostic capture](CORRELATION-CAPTURE-BOUNDS.md) adds a collector-group deadline, per-command kill escalation, a sixteen-pod log cap and explicit timeout markers. Partial evidence and original gate outcomes remain; this is diagnostic process control, not serving recovery or a network-cause fix.


[Capture-marker audit controls](CAPTURE-MARKER-AUDITS.md) block explicit error or incomplete-capture sentinels even when request receipts match. Marker bytes are digest-bound without content export; legacy marker absence is not proof of completeness. Original quality gates, failures and acceptance dependencies remain unchanged.


[Development phases in the dashboard and portal](DEVELOPMENT-PHASES-UI.md) share a read-only seven-phase catalog, recorded review metadata and evidence/prerequisite links. The protected console API retains reader authorization; public demo data excludes private reviewer fields. Planning status does not approve labels, start workloads or authorize release.


[Approval ownership in operations and handover](APPROVAL-POLICY-VISIBILITY.md) now uses the running gateway assessment alongside persisted state. Foreign/inherited/unavailable ownership holds relevant controls and labels stored canaries accurately; default persistent limitations and all server gates remain. No policy was enabled or distributed durability/production acceptance claimed.


[Windows fault-fixture cleanup](WINDOWS-FAULT-FIXTURE-CLEANUP.md) closes six test-only SQLite handles explicitly while preserving transaction and fault assertions. The previously failing 38-test selection now has zero errors; runtime durability and acceptance dependencies remain open.


[CPU watchdog finalization](WATCHDOG-FINALIZATION.md) now attempts every owned file close after journal/write/close failure or cancellation while retaining the blocking claim on uncertainty. Three pre-fix failures are retained; native Windows verification passes 68 tests with ten Linux-only skips. This does not accept real-model supervision or staging.


[Interrupted helper scope validation](BRIDGE-SCOPE-DRAIN.md) applies normal scope checks while draining pending replies. Late preparation binds cleanup to the same scope; invalid or changed identities remain unconfirmed. Five pre-fix failures are retained; native Windows verification passes 77 tests with ten Linux-only skips. No real-model or kernel-containment acceptance is implied.


[Cancellation during owned-scope abort](CGROUP-ABORT-CANCELLATION.md) now attempts owned-scope cleanup after handled child-cleanup cancellation, retains uncertain receipts/claims and re-raises the original interrupt after releasing the lock. Two pre-fix failures are preserved; native Windows verification passes 101 tests with 30 Linux-only skips. Actual delegated containment and real-model supervision remain unaccepted.


[Cancellation during CPU bridge cleanup](BRIDGE-CLEANUP-CANCELLATION.md) now attempts owned launcher wait and independent pipe closure after handled cancellation, preserves the first interrupt and never caches cancelled cleanup as success. Two pre-fix failures are retained; native Windows verification passes 109 tests with 30 Linux-only skips. Actual remote-scope/model acceptance remains pending.


[Native observer stop correctness](OBSERVER-STOP-CORRECTNESS.md) separates signal, wait and parent-log cleanup while preserving uncertainty/cancellation. Three pre-fix failures are retained; Windows selection passes 118 tests with 30 Linux-only skips. Two real owned read-only observers stopped in 0.002707 s normally and 3.012577 s with injected cancellation/timeout/kill. These are observer intervals, not model or service recovery acceptance.


[CPU helper cleanup lifecycle](HELPER-CLEANUP-LIFECYCLE.md) refuses prepare/release after cleanup starts, even if cleanup is empty, unconfirmed, failed or interrupted. Abort/exit receipt handling and explicit cleanup retry remain available. Two pre-fix failures are preserved; Windows selection passes 124 tests with 31 platform skips. Linux pipe/CI results are separately source-bound; no model or kernel acceptance is implied.


[Guarded helper finalization](HELPER-FINALIZATION.md) forces nonzero exit after final cleanup failure/unconfirmed status and attempts sanitized phase/primary-error reporting. Two pre-fix boundary failures are retained; Windows selection passes 131 tests with 32 platform skips. The Linux no-workload child-process fault check is separately source-bound in CI; no model/kernel or recovery acceptance is implied.


[Uncertain cgroup creation](CGROUP-CREATION-UNCERTAINTY.md) now retains the claim when directory creation may have occurred without an ownership receipt. Unknown scopes are not adopted/removed or called empty; known owned cleanup and exclusive-refusal behavior remain. Two pre-fix failures are retained; Windows selection passes 137 tests with 32 platform skips. These are ordinary filesystem fault fixtures, not kernel/model acceptance.


[Startup pipe cleanup](STARTUP-PIPE-CLEANUP.md) independently attempts remaining descriptors, preserves primary failure/cancellation and avoids retrying an uncertain write close by number. Unconfirmed closure retains the claim. Two pre-fix failures are retained; Windows selection passes 144 tests with 32 platform skips. New cases use simulated descriptors/factories, not real pipes or kernel/model acceptance.

[Cooperative SQLite backup-copy budget](BACKUP-COPY-BUDGET.md), [native lock/retry probe](../evidence/backup-copy-budget-probe-2026-12-21.json), [source/preservation ledger](../evidence/backup-copy-budget-provenance-2026-12-21.json) and [parent portability CI](../evidence/backup-portability-ci-50788967506.json) retain the five-second parent wait, candidate timeout/cleanup and scope limits. These are owned temporary SQLite observations, separate from model and full-service recovery.

[Shared restore-copy budget](RESTORE-COPY-BUDGET.md), [native probe](../evidence/restore-copy-budget-probe-2026-12-21.json), [source/preservation ledger](../evidence/restore-copy-budget-provenance-2026-12-21.json) and [parent copy-budget CI](../evidence/backup-copy-budget-ci-50792250703.json) preserve the parent wait and candidate timeout/cleanup scope. No new model, serving or full-service recovery acceptance.

[SQLite logical restore fidelity](SQLITE-RESTORE-INTEGRITY.md), [parent/candidate corruption controls](../evidence/sqlite-restore-integrity-probe-2026-12-21.json), [source/preservation ledger](../evidence/sqlite-restore-integrity-provenance-2026-12-21.json) and [parent restore-budget CI](../evidence/restore-copy-budget-ci-50796397201.json) retain the four reproduced false acceptances and their blocking controls. No row payloads, source credentials or live database contents are published.

[Staging response contracts](STAGING-RESPONSE-CONTRACT.md), [parent/candidate observations](../evidence/staging-response-contract-probe-2026-12-21.json), [source/preservation ledger](../evidence/staging-response-contract-provenance-2026-12-21.json) and [parent SQLite-integrity CI](../evidence/sqlite-restore-integrity-ci-50800193539.json) retain nine false passes, three crashes and the blocking protocol controls. They are MockTransport/ASGI software evidence, not real identity, quality or private staging acceptance.

[Advisory staging intake](STAGING-EVIDENCE-INTAKE.md), [parent/candidate records](../evidence/staging-intake-probe-2026-12-21.json), [source/preservation ledger](../evidence/staging-intake-provenance-2026-12-21.json) and [parent response-contract CI](../evidence/staging-response-contract-ci-50803297558.json) retain eleven false classifications, two malformed-record crashes and their blocking controls. Synthetic approved-environment declarations are not actual staging or independent acceptance.

[CPU switchback failure, source and offline commands](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md), [original ZIP](../evidence/kubernetes-admission-failure-50807079501.zip), [archive audit](../evidence/kubernetes-admission-failure-50807079501.audit.json), [provenance](../evidence/kubernetes-admission-failure-50807079501.provenance.json) and [CI aggregate](../evidence/staging-intake-ci-50807079803.json) preserve the restored-route English ConnectTimeout. Offline audits return 0/0/2; no unchanged retry or causal fix is claimed.

[Early promotion failure capture and reproduction](PROMOTION-ROUTE-FAILURE-CAPTURE.md) document the source-observed gap exposed by the retained 21 December run. Four new POSIX shell test methods are synthetic controls; see PR #19 for same-revision CI. No new native, GPU or private staging measurements are claimed.

[Early promotion CI outcome](../evidence/promotion-route-capture-ci-50982445465.json): source `ed0ad08`, tested merge `8c9ec81`; engineering/PostgreSQL pass, CPU final traffic gate blocks after 351/352 continuous requests complete. This records upstream logs/manifest; new ZIP byte retention and failed-request inspection remain pending. [Interpretation and fixture recovery timings](PROMOTION-ROUTE-FAILURE-CAPTURE.md).
