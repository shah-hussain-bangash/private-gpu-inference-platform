# Verification evidence and revision history

[Windows backup/manifest portability](BACKUP-PUBLICATION-PORTABILITY.md): unchanged parent 2 / 0.225 s / 2 errors; candidate related native selection 58 / 27.737 s / 2 explicit capability skips, no failures/errors. Eight new backup methods include pending release/canary/audit copying and publication faults. Hashing ran independently of the skipped real-symlink case. [Exact source and native probe](../evidence/backup-portability-provenance-2026-12-21.json).

[Durable evidence-check verification](DURABLE-EVIDENCE-CHECKS.md): parent 3 / 2.616 s / 3 failures; final native selection 92 / 44.465 s / 3 capability/integration skips, no failures/errors. A separate development run of 39 had two unresolved Windows backup/manifest errors; it is not relabelled as passing. [Exact source and retained phases](../evidence/durable-replay-intent-provenance-2026-12-21.json).

[Basic readiness consistency](READINESS-PROBE-FAILURES.md#basic-gateway-readiness--21-december-2026): parent one test / 0.035 s / five failed subtests (HTTP 200 for malformed truthy values); final related native Windows selection 36 / 5.366 s / one optional SDK skip, no failures/errors. [Exact source/preservation ledger](../evidence/basic-readiness-provenance-2026-12-21.json).

[Stream delivery regression evidence](STREAM-DELIVERY-DEADLINE.md): parent 2 tests / 13.096 s / 2 failures; final related Windows selection 81 / 32.480 s / one optional SDK skip, no failures/errors. Five new delivery controls passed. Local Ruff unavailable; same-head remote checks are required. [Sanitized source/preservation ledger](../evidence/delivery-deadline-provenance-2026-12-21.json).

## Software verification checkpoint — 16 December 2026

Source `15a5605a99dfdb29ab2bc520df9bd673590b1fb9`, tested merge `bb9aaf3453efd908d42eaaa95d4edbb4bb102ba8`: engineering, PostgreSQL and CPU CI passed 803 tests each, skips 4/4/7, coverage 77%. [Complete aggregate](../evidence/failure-path-audits-ci-49735454895.json) binds the actual reports and three separate audit steps. Its successful rehearsal does not demonstrate scheduling after an actual new failure. [Archived preceding failure](FAILED-REHEARSAL-AUDITS.md) remains blocked and unresolved. No independent/model/staging acceptance follows from these passes.

Historical worker restarts recorded correct post-outage answers but omitted baseline correctness; they cannot meet the newer criterion retrospectively. [Field inventory and limits](RECOVERY-CORRECTNESS.md). Model-quality results and the final held-out pause are unchanged.

[Stream-contract observations](UPSTREAM-STREAM-CONTRACT.md#comparable-adapter-observations--14-december-2026): four malformed regressions failed before the fix; identical-byte comparison now rejects all four. Expanded 18/1.332 s and related 91/74.160 s passed without skips, with lint/types passing. Native HTTP uses synthetic responses; no real-model quality/performance/recovery result follows.

[Process approval checks](PROCESS-OWNED-APPROVALS.md#observed-checks--14-december-2026): final 14/24.033 s plus 57 related/84.936 s, no skips, required lint/types passed. Four fresh Python/ASGI probes and one owned fork verify ownership boundaries, dual-write refusal and post-repair revalidation. Legacy inference is label-copying; no real-model/performance/recovery acceptance was measured.

[Evidence-fence observations](LOCAL-EVIDENCE-FENCE.md#observed-local-evidence--14-december-2026): 14 tests/27.248 s plus 43 related/54.490 s, no skips, required lint/types passed. Five new Python/ASGI probes verify matching identities and conditional hold persistence, and explicitly retain the dual-write failure. No real-model or full recovery measurements were run.

[Network-counter verification](NETWORK-COUNTER-DIAGNOSTICS.md#local-evidence--14-december-2026): final 48 checks / 5.310 s / no skips, required lint/types and shell syntax passed. One retained owned loopback connection provides native read-only counter evidence, separate from executable-stub collector tests and future real Kind integration. The ledger retains the failed development fixture and 100 prior artifacts.

[Offline worker-manifest checks](OFFLINE-WORKER-MANIFEST.md#observed-checks--14-december-2026): final combined 67/67 in 61.157 s, no skips, plus required lint/type checks. New manifest tests use dummy staged files, subprocess CLI and HTTP mocks; no real model loads or new load/recovery measurements. The linked ledger pins executed bytes and 98 retained artifacts.

[Worker declaration verification](WORKER-IDENTITY-CONSISTENCY.md#reproduce): final 14/14 identity tests, 39/39 related regressions, no skips; required lint/type checks pass. One owned ephemeral HTTP worker returned synthetic responses. No GPU, final evaluation, load/recovery or independent acceptance was run; exact executed hashes are retained in the linked aggregate.

## Frozen workstation admission — 14 December 2026

[Admission checks](FROZEN-RELEASE-ADMISSION.md): 17/17 in 8.788 s, no skips; lint/mypy passed. Actual pending-review and missing-requirement scenarios returned validation 422, promotion/canary 409 with zero readiness/generation calls; existing stable state was preserved. Positive tests stub checker/review protocols and never approve the real manifest. Final refusal rehearsal exit 0/read-only database checks are recorded separately from the first full stdout trace and later truncated output capture. Required full committed-source CI/tested revision are in draft PR #19.

## Managed release evidence binding — 14 December 2026

[Guard/circuit evidence](RELEASE-EVIDENCE-BINDING.md): final 16/16 in 45.682 s, release-store 10/10 in 0.020 s; PostgreSQL target guard passed with one native integration skip locally. Lint/mypy passed. Initial invalid fixture setup and the observed failed-audit/source-restoration regression are retained separately; the latter is covered by a process-local hold with explicit durability limits. An actual ASGI fixture blocked stale promotion twice, then permitted fresh validation/promotion and rollback to stable at generation five. Full committed-source CI and the separate dedicated PostgreSQL transaction command are tracked in draft PR #19. No frozen final/model/staging acceptance follows.

## Synthetic document journey — 14 December 2026

[Workflow checks](SYNTHETIC-DOCUMENT-JOURNEY.md): 24/24 in 2.615 s; existing task API 18/18 in 1.405 s and operations 16/16 in 15.293 s, no skips. Required lint/mypy passed. One English and one Arabic ASGI fixture completed gateway-receipt/span joins and simulated review; fresh read-only checks found two gateway observations, two version-2 records, six audit events and both SQLite integrity checks OK. The initial 20-case run had one fixture-override ordering failure, retained separately. These are synthetic control checks, not model/actual human/staging acceptance. Publication CI/tested merge are tracked in draft PR #19.

## Explicit application task contract — 14 December 2026

[Task API evidence](KNOWN-TASK-CONTRACT.md) records 17/17 synthetic tests in 1.959 s; existing gateway 5/5 in 0.830 s, inference capabilities 14/14 in 13.058 s, and managed release 10/10 in 0.031 s passed without skips. Required lint and the two-file mypy check passed. The initial 15-test run had one fixture revision-name assertion failure; correction and later results are retained. Full local discovery passed 545 tests in 185.436 s (543 passed; two PostgreSQL fixture skips). Four production modules were then normalized from CRLF to LF only; contract/compiler/test bytes are unchanged and both raw/publication digests are retained. A subsequent cross-version decoder guard adds a simulated error-path check; the final task suite passed 18/18 in 1.698 s on LF sources. The earlier full local run is not attributed to that follow-up revision; full publication CI and tested revisions are recorded in draft PR #19. No model quality, live endpoint, independent labels or private staging acceptance follows.

## Fixed CPU descendant scenario — 14 December 2026

[Scenario report](CPU-DESCENDANT-SCENARIO.md): Linux descendant 4/4 (one real process tree), watchdog 38/38, existing containment 20/20; required lint passed. Windows descendant 3 passed/1 skipped and watchdog 28 passed/10 skipped. Native session/lifetime behavior is separate from simulated scope abort; real delegated containment remains pending. An initial fixture syntax failure is retained. Source/test digests and 88 preserved prior artifacts plus unchanged frozen inputs are in the [evidence record](../evidence/cpu-descendant-scenario-2026-12-14.json); publication CI is tracked in draft PR #19.

## External watchdog/owned helper — 14 December 2026

The [CPU-only external watchdog/WSL bridge](EXTERNAL-WATCHDOG-BRIDGE.md) adds a caller-pinned owned observer, same-snapshot physical/commit checks, bounded strict private RPC, cooperative helper lease and conservative cleanup/overlap receipts. The native cross-OS preflight remains **failed at preparation**, with confirmed cleanup and no workload release. The [fixed descendant scenario](CPU-DESCENDANT-SCENARIO.md) is now implemented and locally checked; actual delegated containment/abort and model startup acceptance remain pending.

Linux new tests: 32/32 in 2.105 s (six real private-pipe cases with no cgroup preparation; 26 pure/simulated cases). Windows: 32 ran in 0.281 s, 22 passed and ten Linux-only cases skipped. Existing host/guard 27/27 in 0.052 s and containment 20/20 in 0.313 s passed; lint passed. Native Windows/WSL run at 11:41 Dubai used exact uncommitted source bytes bound in provenance, refused the root scope before workload release, and confirmed helper/observer cleanup. Its 0.338171 s coordinator interval is not model latency/RTO. Observer prefix remains incomplete (one sample, no terminal); empty stderr digests and permitted aggregate journals are retained. Full publication CI and tested revision are recorded in draft PR #19. Frozen quality/review/held-out inputs and 84 prior artifacts remain unchanged.

## Workload containment foundation — 14 December 2026

The [owned workload containment primitive](WORKLOAD-CONTAINMENT.md) adds paused new-child handshakes, scoped process cleanup, outside-checkout persistent claims and wait/empty-scope receipts. Twenty tests separate simulated cgroup files from two native CPU handshakes; the native read-only WSL delegation check refused startup before any write. External host watchdog/bridge, actual delegated containment and real-model supervision remain pending. [Bounded experiment proposal](BOUNDED-STARTUP-EXPERIMENT.md); no execution authorization follows.

Twenty targeted tests passed in 0.325 s (18 simulated scope/handle controls, two native CPU handshake cases with fake membership files). Earlier 12/19-test intermediate runs also passed. These do not test native kernel containment, model descendants or a host-memory budget. Read-only native preflight refused the current scope with ValueError and created no files/cgroup/workload. New primitive is separate from unchanged OwnedVllm/model runners. Source hashes, 83 prior artifacts/four frozen inputs and unchanged development data are recorded in the linked foundation ledger. Project lint/publication CI and tested revision are recorded in draft PR #19; no GPU or held-out run occurred.

## Candidate reconciliation — 14 December 2026

The [candidate capability matrix and prioritized gaps](CANDIDATE-CAPABILITY-MATRIX.md) reconcile main/PRs #3/#4/#12/#19 at exact revisions, retain PR #12's failed prompt experiment and distinguish current read-only capacity points from startup acceptance. No older branch was merged and the frozen candidate/quality inputs remain unchanged.

Fetched main and older PR heads without changing the working branch. Verified Git ancestry/ahead-behind counts, intrinsic changed-file inventories, per-file blob hashes, challenge JSON semantic equality and preserved exact frozen bytes. Read-only Windows memory/GPU and already-running WSL memory/cgroup observations show nominal headroom but no writable delegated cgroup; model-safe host budget and real supervision remain pending. No model was started or service/system setting changed. The newly retained PR #12 artifact is the original failed historical report, not a new score. Source/workflow/runtime/tests are unchanged; no local unit rerun for this evidence/documentation milestone. Publication CI/results are recorded in draft PR #19.

## Acceptance checkpoint — 14 December 2026

Rechecked inspected source `08acaca1c165a4091b536d02f404afa4cbd72b35`, clean working tree and draft/unmerged PR #19; the fetched discussion/review timeline was empty. The actual label manifest is still pending. `python -m rehearsal.workstation_audit` returned expected exit 1 with verified retained-bundle consistency, blocked release and pending held-out review. This replay covers the historical successful December 11 bundle; it is separate from the later failed-startup decision and adds no inference/approval. The [acceptance handoff](ACCEPTANCE-HANDOFF.md#historical-verification-checkpoint) now distinguishes SQLite/PostgreSQL transaction fixtures, publication CI and the retained TCP failure from the remaining quality/GPU/staging dependencies. This increment changes documentation only; the local unit suite was not rerun. Current publication CI/tested revision are recorded in draft PR #19.

## PostgreSQL evidence retention — 14 December 2026

The [PostgreSQL audit-fault observation](POSTGRES-ROLLBACK-AUDIT-FAULT.md#retained-observation--12-december-2026) is now retained as exact Git-tracked ZIP/JSONL bytes plus source/run provenance. The 12 December dedicated command passed two tests without skips on PostgreSQL 16.16 over TLS. Offline byte/aggregate replay adds no database run, real-model score, service-recovery measurement or acceptance result.

Verified uploader/archive/member SHA-256 digests, exact six-check aggregate, final synthetic revision state, measured test/workflow Git source hashes, 77 prior artifacts, four frozen inputs and unchanged development data. The documented offline command was executed successfully; no database was started. Tests/runtime/workflows are unchanged, so the local unit suite was not rerun for this evidence/documentation increment. Publication CI and tested merge revision are recorded in draft PR #19. Original local guard-only skip, dedicated PostgreSQL observation, SQLite controls and GPU evidence stay separate.

The [dedicated PostgreSQL rollback audit-fault fixture](POSTGRES-ROLLBACK-AUDIT-FAULT.md) adds a separate new loopback CI database, guarded target/empty-schema checks and the actual adapter exception/reopen/retry sequence. Generic full-suite jobs skip this integration; the dedicated CI step must execute it separately. No local database or runtime behavior changes, real-model rollback or service-recovery acceptance follow.

Local `python -m unittest discover -s tests -p test_postgres_rollback_atomicity.py -v` ran two tests: one target-guard test passed (12 refusal subcases), one actual-database test skipped because its dedicated fixture was unavailable. Project lint passed. This is not a local PostgreSQL pass. Dedicated CI results, actual server/TLS observations, artifact and tested revision are recorded in draft PR #19. Full local regression was not rerun for this test/workflow/documentation increment. Existing historical artifacts and frozen inputs remain unchanged; no model execution or label approval occurred.

The [rollback audit-write fault control](ROLLBACK-AUDIT-ATOMICITY.md) verifies that a rejected rollback event preserves active/previous revisions, approval, live canary, generation and history across reopening. Removing the owned synthetic fault permits exactly one persisted rollback to the intended previous revision; stale retries remain blocked. Existing behavior passes without runtime changes. This is disposable SQLite evidence, not PostgreSQL fault injection or service recovery.

The new targeted fault-injection regression passed one test in 0.008 s; ten existing managed-release tests passed in 0.034 s. Project lint and 668 checked documentation links passed. It covers wrong-target refusal, audit insertion failure, reopening before retry, successful rollback despite a pending canary traffic gate, persisted cleanup and stale-generation refusal. No runtime failure was found or fixed. Full local regression was not rerun for this test/evidence/documentation increment; publication CI and tested revision are recorded in draft PR #19. Prior artifacts, frozen inputs and the synthetic development corpus remain unchanged.

The [12 December connection-failure analysis](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md) retains a CPU Kubernetes run with 85/86 completed requests and 42/43 correct pairs. One Arabic TCP connection timed out; route/Pod snapshots stayed unchanged and the checkpoint remained complete. The unchanged continuity assertion correctly failed. No timeout repair, language-specific cause, real-model result or staging acceptance is established.

Eight targeted correlation tests passed in 0.110 s, including a new archived-failure regression. It verifies failure accounting and a complete matching checkpoint, not a repaired network. Existing audit replay returns expected exit 1 with five failed completeness/receipt checks; 85 response IDs join and trace exports have no rejected rows. The exact ZIP, replay and provenance are retained in the linked report. Full local unit regression was not rerun for a test/evidence/documentation increment; publication CI and tested merge revision are recorded in draft PR #19. Frozen inputs, development dataset and 73 prior evidence artifacts remain unchanged. No model run or approval occurred.

The [engineering case study](ENGINEERING-CASE-STUDY.md) packages existing quality, serving, recovery and failure evidence for technical review. This is documentation only: numeric/profile claims were checked against the retained reports; all 73 prior evidence artifacts, four frozen inputs and the development dataset bytes remain unchanged. Relative links and whitespace checks passed. No local unit suite rerun was needed for prose changes; publication CI/skips/tested revision are recorded in draft PR #19. No new model measurement, label review or acceptance result occurred.

The [development label packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md) is generated from the unchanged dataset checksum, with 18 pairs/36 language sections, collapsed unreviewed keys and 75 blank reviewer placeholders. Four rendering/read-only/escaping/check-mode controls pass in 0.058 s; project lint passed. Default CLI output regenerates exactly and `--check` confirms current text, not label approval. [Exact hashes and preservation](../evidence/development-review-provenance-2026-12-12.json) retain 71 prior artifacts/four frozen inputs and unchanged bilingual/strict reports. No semantic or browser visual acceptance was performed. The full local suite was not rerun for this isolated generator; publication CI/skips/tested revision are recorded in draft PR #19.

The [synthetic development pack](BILINGUAL-DEVELOPMENT-STRESS.md) adds 18 annotated pairs/36 cases and six offline controls, all passed in 0.077 s; project lint passed. Counts and shortcut scores are author-labelled structural evidence, with no independent semantic review or model run. [Exact byte/source/test verification](../evidence/development-stress-provenance-2026-12-12.json) preserves the CRLF dataset bytes, 69 prior artifacts and four frozen inputs; all older bilingual/strict reports replay unchanged. The full local suite was not rerun for this isolated new data/offline module; publication CI/full-suite skips and tested merge revision are recorded in draft PR #19.

The [recorded-repeat audit](WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december) adds seven local tests, all passed in 1.985 s; project lint passed. It verifies 13 recorded settings, seven declared artifact fingerprints, three platform fields and 120 paired output positions while retaining source differences/runtime gaps. [Hashes and exact CLI replay](../evidence/quality-repeat-provenance-2026-12-12.json) preserve 67 prior artifacts/four frozen inputs and unchanged bilingual/strict decisions. The full local suite was not rerun for this isolated new module; publication CI/full-suite skips and tested merge revision are recorded in draft PR #19. No new inference, quality gate, timing/cost attribution or actual label approval occurred.

The [readiness helper fix](READINESS-PROBE-FAILURES.md) retains two pre-fix guard-control errors, one warning-classification assertion and two passing controls. The same five-test draft passes after the change in 24.078 s. Full local regression: 445 tests in 210.349 s, 444 passed/one isolated-PostgreSQL skip; project lint passed. [Exact hashes and replay](../evidence/readiness-guard-failures-2026-12-12.json) preserve 66 prior artifacts/four frozen inputs and unchanged bilingual/strict decisions. Publication CI/skips/tested merge revision are recorded in draft PR #19. These are disposable callback faults, not measured GPU/service recovery.

The [joint bilingual view](BILINGUAL-ERROR-ANALYSIS.md#joint-englisharabic-correctness--12-december) adds six local tests, all passed in 8.395 s; project lint passed. Exact CLI/report replay and original per-language analysis match, with [seven source/test/validator hashes](../evidence/bilingual-pair-provenance-2026-12-12.json), 64 prior artifacts and four frozen inputs verified. This isolated new offline module changes no existing serving/evaluator/release code; the full local suite was not rerun. Publication CI/full-suite skips and tested revision are recorded in draft PR #19. Counts re-aggregate the original exposed traces; no new inference, independent labels or acceptance gate was added.

The [canary restart guard](CANARY-RESTART-CONSISTENCY.md) adds four disposable SQLite controls: pre-fix two failures/two passes, then four passes. Full local regression ran 434 tests in 268.634 s (433 passed, one isolated-PostgreSQL skip); project lint passed. [Hashes and preserved state/evidence](../evidence/canary-restart-consistency-2026-12-12.json) retain 63 earlier artifacts/four frozen inputs and unchanged historical quality/strict decisions. The dedicated PostgreSQL workflow has additional conditional checks; actual publication CI/tested merge revision is recorded in draft PR #19. No timed recovery, new model result or independent acceptance occurred.

The [README](../README.md) now presents the contribution, historical quality/performance comparison, local demo and open acceptance gates before detailed forensic links. This documentation-only consolidation changes no source, measurement, fixture, frozen input or release decision. Local checks verified report-backed numbers/settings, preserved all 63 prior evidence artifacts/four frozen inputs and validated relative links. Existing 430-test results remain tied to their original implementation; publication CI/tested merge revision is recorded in draft PR #19. [Detailed evidence](EVIDENCE-INDEX.md) retains the removed front-page detail.

The [dataset input fix](BILINGUAL-ERROR-ANALYSIS.md#strict-dataset-decoding-before-scoring--12-december) adds six synthetic boundary tests. Pre-fix testing retained 12 subtest failures/14 errors; all six pass after strict JSON/schema validation. Full regression: 430 tests in 190.678 s, 429 passed/one isolated-PostgreSQL skip; project lint passed. [Exact source/test hashes and replay](../evidence/dataset-json-boundary-2026-12-12.json) preserve 62 prior artifacts/four frozen inputs and unchanged valid-data scoring. The older routing snapshot retains its original evaluator fingerprint; only that fingerprint/selector line differ at current source. No model request, actual label approval or release acceptance occurred. Current publication CI is recorded in draft PR #19.

The [task-routing audit](BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december) adds eight CPU tests. Full local regression ran 424 tests in 188.999 s (423 passed, one isolated-PostgreSQL skip); project lint passed. An initial targeted run found duplicate cue prediction (136 calls instead of 76); the implementation now reuses predictions and all eight tests pass. [Report](../evidence/routing-cue-analysis-2026-12-12.json) and [source/test hashes](../evidence/routing-cue-provenance-2026-12-12.json) preserve 60 older artifacts/four frozen inputs and exact historical error-analysis replay. These are 76 deterministic cue predictions, zero model requests, and author-defined stress labels, with no quality promotion or independent acceptance. Publication CI/tested revision are recorded in draft PR #19.

The [owned CPU fixture controls](WINDOWS-HOST-MONITOR.md#owned-timer-cleanup-fixtures--12-december) add 11 fake-handle tests and two separately retained native Windows success cases. Local regression ran 416 tests in 211.568 s (415 passed, one isolated-PostgreSQL skip); targeted Windows tests passed in 0.020 s and project lint passed. Exact tested bytes were committed as `63d30d3`, followed by native active-timer/natural-exit cleanup cases at that clean revision. [Hashes and limits](../evidence/owned-cpu-provenance-2026-12-12.json) retain 56 older artifacts/four frozen inputs. No GPU/inference, actual label or service-recovery acceptance occurred. Publication CI/tested revision are recorded in draft PR #19; release remains blocked.

The [v2 host-monitor guard](WINDOWS-HOST-MONITOR.md#windows-freshness-fixtures--12-december) adds 15 guard controls; all 27 monitor/guard tests passed on Windows/Linux. Full regression ran 405 tests in 284.277 s, with 404 passed and one isolated-PostgreSQL skip; project lint passed. Exact tested bytes were committed as `5d8cc0d`, then two native Windows/CPU fixture cases ran at that clean revision. [Hashes and scope](../evidence/host-guard-provenance-2026-12-12.json) preserve 51 old artifacts/four frozen inputs and exact v1 journal replay. No GPU/inference, service-recovery or actual label acceptance occurred. Publication CI/tested revision are recorded in draft PR #19; overall release remains block.

The [Windows memory-journal implementation](WINDOWS-HOST-MONITOR.md) has 12 CPU/fake-native tests, passed on Linux and native Windows. Full local regression ran 390 tests in 210.568 s, with 389 passed and one isolated-PostgreSQL skip; project lint passed. Exact tested source/test bytes were then committed as `166bac7`. Three separate native Windows trials at that clean revision retained normal observations, synthetic-floor breach and an incomplete prefix after terminating only the new observer. [Exact hashes and scopes](../evidence/windows-host-monitor-provenance-2026-12-11.json) preserve 45 older artifacts and four frozen inputs. No GPU/model/held-out or service-recovery acceptance occurred. Publication CI/tested revision are recorded in draft PR #19; overall release stays blocked.

The [host-event follow-up](WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up) verifies 36 private XML hashes, five archived script/report hashes, 39 prior artifacts and four unchanged frozen inputs. Six CPU arithmetic/scope controls pass; one earlier hand-entered MiB expectation error is retained in the [ledger](../evidence/host-incident-provenance-2026-12-11.json). Host pressure is observed, with restart cause unconfirmed. No application/repository tests/workflows changed; full local regression was not repeated. Base `c201dd9` had all three workflows passing with 378 tests per test job and dependency skips; publication CI/tested revision are recorded in draft PR #19. No GPU startup, inference, held-out or new recovery acceptance occurred.

The [instrumented startup interruption](WORKSTATION-INTERRUPTION-2026-12-11.md) retains an incomplete checkpoint, four process traces, seven CPU fake-library controls and a separately labelled manual CPU-dashboard restoration. Four release-table inventories matched the private pre-restart copy and SQLite integrity passed. HTTP 200 points are not an RTO or full-service acceptance. No application/tests/workflows changed; full local regression was not repeated. Twenty-eight prior artifacts and four frozen inputs remain unchanged, with historical audit/failed-startup decision still blocked. Base `bf1ec59` had three passing workflows with 378 tests per test job and dependency skips; publication CI/tested revision are recorded in draft PR #19.

The [conditional allocation-profile control](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md#conditional-profile-follow-up) has eight CPU fake-driver checks and one distinct native observation. Both capability attributes were false; the resulting zero-flag 2 MiB create/release succeeded. No RDMA-on hardware/model path was tested. [Exact hashes and preservation ledger](../evidence/cuda-profile-provenance-2026-12-11.json) separate this evidence from acceptance. Application/tests/workflows/frozen inputs are unchanged; full local regression was not repeated. Base `27d5a9b` had three passing workflows with 378 tests per test job and dependency skips. Publication CI/tested revision are recorded in draft PR #19. Release remains blocked.

The [one-granule CUDA diagnostic](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) performed one real 2 MiB create/release, both API results 0, with no mapping/model or context-create/retain calls. Six CPU fake-driver controls are separate from that native observation. This evidence/scripts/docs increment changes no application/repository test/workflow implementation; the full local suite was not repeated. Base `d0f7dff` had 378 tests (377 passed, one PostgreSQL skip) and all three workflows passed. Publication CI is recorded in draft PR #19; the earlier OOM and acceptance gates remain unresolved.

The [paired error-analysis JSON boundary](BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary) adds three subprocess tests using retained exposed/synthetic inputs. Seven pre-fix assertions failed for permissive decoding/private-path errors; corrected tests reject those inputs and reproduce the valid archived diagnostic semantically. [Exact hashes and verification](../evidence/quality-error-json-boundary-2026-12-11.json) retain the finding separately from any quality/promotion claim. No model/held-out request or frozen-policy change occurs.

Diagnostic-boundary increment local regression: **378 tests in 152.424 s**, 377 passed and one isolated-PostgreSQL skip. Project lint passed. The original paired diagnostic remains byte-preserved and semantically reproducible, four frozen inputs and fourteen earlier success/failure artifacts are unchanged, and historical consistency/failed-startup decisions still reproduce block. Publication CI and tested revisions are recorded separately in draft PR #19.

The documentation-only [acceptance handoff](ACCEPTANCE-HANDOFF.md) separates generic console smoke evidence from the frozen final-quality contract, records all 11 gates from the retained failed startup and preserves the agreed counts/settings. No source, tests, policy, labels, raw evidence or runtime behavior changed. The full local suite was not repeated for this documentation change; base `aa2f3e6` had 375 tests (374 passed, one PostgreSQL skip) and all three workflows passed. Link/factual-preservation checks and publication CI are recorded in draft PR #19.

The [report-parent/symlink boundary](FINAL-QUALITY-PROVENANCE.md#report-storage-parent-and-symlink-boundary) fixes destination-only checking that could let atomic replacement put a report inside the checkout. Four POSIX temporary-filesystem tests reproduce the shared/final defects and preserve safe external-storage controls; all 22 existing final tests pass. [Exact tested hashes and evidence](../evidence/report-symlink-boundary-2026-12-11.json) distinguish these fixtures from native Windows acceptance or any model/held-out run. Review and frozen inputs stay unchanged.

Report-boundary increment local regression: **375 tests in 154.263 s**, 374 passed and one isolated-PostgreSQL skip. Project lint passed. Four frozen inputs and fourteen earlier success/failure artifacts remain byte-identical; historical audit and the failed-startup decision still reproduce block. Publication CI and its tested revision are recorded in draft PR #19 separately from these local results.

The [query-only CUDA capability observation](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#query-only-cuda-capability-observation) completed one real metadata probe: VMM supported, 2 MiB minimum/recommended granularity for the stated zero-flag profile, inactive local contexts before/after and no public allocation/create/reset APIs. Four separate CPU fake-driver controls passed. This evidence/scripts/docs increment changes no application or repository test implementation; the full local suite was not repeated. Base `8f18c72` had 371 tests (370 passed, one PostgreSQL skip) and all three CI workflows passed. Publication CI and its tested revision are recorded in draft PR #19; capability is not repaired startup or acceptance.

The [final evaluation progress checkpoints](FINAL-QUALITY-PROVENANCE.md#completed-evaluation-progress-checkpoints) retain each completed variant/corpus run before later evaluation. Four new mocked tests reproduce the former missing-progress behavior and cover save failure/cancellation without allowing partial evidence. Existing final-retention tests also pass. [Exact hashes and evidence](../evidence/final-progress-checkpoints-2026-12-11.json) distinguish these software checks from any real held-out/GPU run; the actual review remains pending.

Progress-checkpoint increment local regression: **371 tests in 151.172 s**, 370 passed and one isolated-PostgreSQL skip. The four new tests and 18 existing final-retention tests passed separately; project lint passed. Historical consistency still verifies/block and the retained failed-startup decision is semantically unchanged/block. Four frozen inputs and fourteen earlier success/failure artifacts remain byte-identical. Publication CI is tied to its tested revision in draft PR #19.

The [direct quality CLI JSON boundary](FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries) rejects duplicate keys and non-finite numbers before decision compilation and sanitises post-argument input errors. Four decoder tests and three subprocess tests cover malformed input and unchanged valid blocked controls. Pre-fix parser/path failures and the earlier fixture-selection errors are retained separately in the [verification ledger](../evidence/quality-json-boundary-2026-12-11.json). No model/held-out request or frozen-policy change occurs.

JSON-boundary increment local regression: **367 tests in 138.677 s**, 366 passed and one isolated-PostgreSQL skip. Project lint passed. Both the latest retained failed-startup suite and the earlier successful serving suite reproduce their existing current blocked decisions through the CLI; the historical consistency audit remains verified/block. Four frozen inputs and fourteen prior success/failure artifacts are unchanged. These are software/offline checks, not new GPU readiness or quality measurements.

The [prompt-only shortcut diagnostic](BILINGUAL-ERROR-ANALYSIS.md#prompt-only-shortcuts-on-exposed-data--11-december) has six synthetic/exposed-data tests and a fixed exposed-only corpus inventory. It quantifies positional credit and always-abstain coverage gaps; predictions see no labels/categories. No model/held-out evaluation or release-policy change occurs. Exact hashes, report regeneration and local results are retained in its [provenance](../evidence/exposed-shortcut-provenance-2026-12-11.json); CI is tied to the publication revision in draft PR #19.

Shortcut increment local regression: **360 tests in 117.616 s**, 359 passed and one isolated-PostgreSQL skip. The six targeted tests passed in 0.030 s; project lint and exact report regeneration passed. Four frozen inputs and 14 earlier success/failure artifacts remain byte-identical. Both historical bundle consistency and the failed-startup decision still replay as blocked.

The [offline allocation-path inspection](WORKSTATION-STARTUP-FAILURE-2026-12-11.md#offline-allocation-path-inspection) adds six synthetic CPU tests and a read-only command. It recognises the installed create/cache-empty/retry layout and compares retained frame lines without importing GPU packages. Current runtime hashes are post-event observations; no new startup, inference, load or recovery trial was performed. Exit 0 is inspection completion, not acceptance.

Local regression: **354 tests in 117.997 s**, 353 passed and one skipped for unavailable isolated PostgreSQL. The six new tests passed separately in 0.022 s; project lint passed. Exact source/test hashes, original failure-artifact preservation and all four unchanged frozen inputs are retained in the [diagnostic provenance](../evidence/startup-allocation-inspection-provenance-2026-12-11.json). Publication CI and its tested merge revision are recorded in draft PR #19 separately from these local results.

The [latest real GPU attempt](WORKSTATION-STARTUP-FAILURE-2026-12-11.md) at clean `9cb5699` failed with driver-reported OOM during extensible-cache allocation. Runtime/model identity and nominal headroom checks passed, but no measurement stage ran. Failure/checkpoint/finalization evidence and separate postflight/status observations are retained; this does not supersede earlier successful scores with zero scores.

The [profile boundary/cause-preservation checks](GPU-TELEMETRY-LIFECYCLE.md#profile-boundary-failure-handling) use mocked telemetry and profile operations. They retain a completed profile, block later work after observed monitor failure, and preserve benchmark errors/cancellation, including fresh cancellation during cleanup. The before-fix failures remain recorded separately; no new hardware/load/recovery measurement is added.

The [telemetry helper lifecycle](GPU-TELEMETRY-LIFECYCLE.md) has ten mock/CPU tests for bounded confirmation, cancellation, retained ownership and retry, plus a separately labelled read-only point snapshot. The ledger preserves the failed loop-guard implementation and test-deadline failure alongside corrected results. No new model quality/load/recovery measurement is added.

The [post-start discovery checks](SERVING-SOURCE-PREFLIGHT.md#post-start-gpu-discovery) separate synthetic UUID/CPU tests and mocked owned-worker cleanup from a read-only workstation inventory smoke result. One valid physical device was observed without logging its ID or starting a model. This adds no bilingual quality, load, GPU-memory or recovery measurement.

The [metadata deadline checks](SERVING-SOURCE-PREFLIGHT.md#bounded-pre-start-metadata) distinguish mocked pre-start failure retention from a disposable CPU query timeout. Three pre-integration subcases exposed missing deadlines; the final helper uses 15 seconds in production and 0.5 seconds for the CPU timeout fixture. No real GPU/model/held-out request or recovery measurement is added.

The [retained workstation audit](WORKSTATION-EVIDENCE-AUDIT.md) verifies seven data hashes, four frozen inputs, four replay source/test hashes, the current decision/delta and paired error analysis without inference. Its six corruption/CLI regression tests use temporary copies. CPU CI requires verified/blocked/pending output and retains the ledger; passing audit consistency does not satisfy release acceptance.

The [execution-envelope tests and replay](FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency) retain the top-level-only gate's failing-before subcases and verify strict phase/failure consistency. The final runner's successful mocked report is also checked against this gate. Historical replay remains blocked; a new versioned result records the execution-gate change without overwriting original GPU measurements or decisions.

The [held-out file-copy checks](FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) reproduce the prior path-only guard gap with exposed synthetic fixtures and mocked request boundaries. The [software evidence](../evidence/heldout-dataset-identity-2026-12-11.json) separates failing-before controls from post-fix tests. No real held-out requests or manifest approvals occur in these checks.

The [semaphore-warning CPU observation](SEMAPHORE-WARNING-2026-12-11.md) ran once on the installed model Python 3.12.16: one known semaphore was visible, one warning emitted, then the known name disappeared without parent unlink and namespace counts returned to zero. It is separately labelled CPU evidence, not new model/recovery measurements or a vLLM cause/fix. The script and exact observation hashes are published for reproduction.

## Real GPU repeat — 11 December 2026

The [new repeat](WORKSTATION-REPEAT-2026-12-11.md) ran on clean source `7c8e6c9`: 120 exposed quality requests, 120 measured load requests, 12 warmups and two controlled worker restarts completed. Outputs reproduce December 7 exactly, including the unsafe Arabic regression. Strict offline decision exits 1/block; diagnostic exits 0. The measured revision already had 313 tests run (312 passed, one local PostgreSQL skip) and three passing GitHub workflows. This publication adds evidence/docs only; fresh held-out review/run remain pending. See [new provenance](../evidence/workstation-provenance-2026-12-11.json) and PR #19 for publication checks.

## Verified implementation snapshot — 10 December 2026

Source `dd5d3f7c3b4349858f4fd7171d89c0b737b10c47`, tested PR merge `b79f3a57d424644559bdf900891a6ac89fd4f367`: 242 local tests ran, 241 passed and one isolated-PostgreSQL test skipped. Seventeen focused report tests passed with runtime warnings treated as errors; lint and whitespace checks passed. [Engineering](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48516351413), [PostgreSQL](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48516351487) and [CPU Kubernetes](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48516351433) CI passed on that source. These are software/fixture checks, not fresh held-out or private-staging acceptance.

This is a dated implementation snapshot, not a live CI badge. The [draft PR](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) tracks later heads. The [evidence index](EVIDENCE-INDEX.md) maps each measurement, original revision, replay and open gate. Counts and publication statements below are historical records of the named stages; they do not describe the current head.

## Original local quality verification — 7 December 2026

The isolated branch starts from local `36d60dd4358ba3f33793c38be28e61fa6c262a49`. GPU/CPU acceptance tested **8355e6889fd921fc8b55f594fbed9f34e282b1b4**, unchanged during both runs. Follow-up `7202884` preserves exact frozen bytes across checkouts and requires baseline requests to complete. Candidate/policy/corpus bytes remain unchanged. [Machine verification record](../evidence/quality-verification.json).

| Check | Result and scope |
| --- | --- |
| Automated suite | 153 tests run, 152 passed, 1 skipped: isolated PostgreSQL DSN absent |
| Branch coverage | 64%, existing fail-under=64 passed; no threshold change |
| Lint | Existing fatal-error selection passed |
| Types | Existing scoped check passed for operations_migrations.py and operations_store.py; not whole-project typing |
| JavaScript syntax | ops.js and portfolio.js passed |
| Dependency consistency | No broken requirements; existing bootstrap pip used because reused environment has no installed pip module |
| CPU acceptance | Disposable fixture block, promotion, stale-generation rejection, persistence and rollback passed |
| Real GPU | Separate synthetic quality/load/restart evidence; fresh held-out inference not run |
| Browser | No UI source changed in this quality task; previous dashboard browser evidence remains historical |
| Images, Kubernetes, shared PostgreSQL | Not rerun locally; Docker access/private staging unavailable |

```bash
ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
node --check platform_local/operations_ui/ops.js
node --check rehearsal/dashboard/portfolio.js
coverage run --branch --source=platform_local,rehearsal -m unittest discover -s tests -v
coverage report --fail-under=64
python -m pip check
python -m rehearsal.local_acceptance > ../release-fixtures.json
```

New tests cover exact review identity, frozen hash tampering, category floors, challenge regressions, incomplete baseline/candidate requests, zero held-out inference while pending, context reservation, manifest hashing and latency summaries. Protocol tests declaring a synthetic GPU report validate its format; they do not supply GPU evidence.

Initial serving attempts stopped before model startup because Windows and WSL disagreed about line endings. Only the isolated checkout's Git setting was aligned; attributes now preserve frozen bytes. Initial pip check could not import pip; existing bootstrap pip completed without package changes. A mock stream lacked its SSE header; the fixture was corrected before tests passed. Failed experimental prompt results are retained.

## Historical remote-CI inspection

At inspection, GitHub main **a6f175441ddb88dfa6e347464268d6a886499188** had successful [Engineering quality](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47758136247), [CPU rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47758136199) and [Enterprise staging rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47758136197) runs. They do not validate the new unpushed local branch or a private GPU deployment. No external CI was triggered for this work.

Original five-test and historical 32-test records describe earlier revisions. CPU/Kubernetes fixtures, CPU models, GPU workstation and fresh held-out results remain separate evidence classes.

## Abstention successor follow-up

The separate development variant and frozen-policy isolation checks are documented in [Arabic abstention development](ARABIC-ABSTENTION-DEVELOPMENT-2026-12-07.md). Its new software results are recorded in [follow-up verification](../evidence/quality-conflict-v2-verification.json); previous counts above remain tied to their original revision.

## Quantity-field follow-up

Separate extraction experiments and software verification are in [Arabic quantity development](ARABIC-QUANTITY-DEVELOPMENT-2026-12-07.md) and [its machine verification](../evidence/quality-fields-development-verification.json). The failed v3 attempt remains retained. Prior counts and performance results above keep their original revisions and scope.

## GitHub publication and additive error metadata

The accumulated local work is published for review in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Main remains unchanged; merging and deployment are separate actions. Use the PR's checks for current remote results; earlier local and CI evidence keeps its recorded revision.

The first PR CPU run passed automated tests and release/recovery fixtures but failed the burst-admission rehearsal because it compared the entire error object to a minimal legacy shape. The new chat-client compatibility metadata adds message/code/type fields while preserving category, request ID and Retry-After. The rehearsal now allows additive fields and still strictly requires HTTP 429, Retry-After 1, a nonempty header request ID, the matching body request ID and capacity_exceeded category. Regression tests reject missing or wrong required fields. No runtime error response or quality threshold is changed by this fix. [Original failed run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47782284309).

The publication check also found that Git could normalize exposed-corpus line endings differently on Linux, breaking the raw dataset hashes in recorded workstation reports. Byte-preserving attributes now cover every evaluation JSON file. The corpus text and labels remain unchanged. A regression test checks every archived paired dataset hash and replays the original challenge decision while preserving the held-out block. A Linux-style export is validated before publication. Historical evidence retains its original recorded hashes and revisions.

The historical CPU-model replay uses `bilingual-holdout-cpu-replay-v1.json`, an exact byte snapshot from main at a6f1754 matching its original recorded dataset SHA-256. Its cases/labels equal the exposed workstation holdout; line endings differ. This is a historical replay alias, not another independent dataset. The CPU workflow selects that snapshot so its original strict hash validation and failed Arabic-extraction decision remain intact. Neither archived report metadata nor thresholds are rewritten. Current workstation corpora keep their recorded byte hashes.

## Restore verification tests

The [restore integrity follow-up](POSTGRES-RESTORE-REHEARSAL.md) adds local unit checks for same-database/nonempty-target refusal, same-count content corruption, sequence changes, source checkpoint drift, archive publication, bounded manifests, sanitised failures and isolated credential configuration. Real PostgreSQL execution is a separately labelled disposable enterprise-CI fixture. It does not run a held-out model evaluation or modify the frozen quality policy.

## Gateway fault follow-up

[Local gateway crash evidence](GATEWAY-CRASH-REHEARSAL.md) now separates lost streams, failed fresh requests, caller-directed standby, replacement state and rollback. Focused protocol/isolation tests passed before the local process run. Both its initial assertion failure and corrected run are retained with exact source revisions. Current CI is tracked in PR #19; prior suite counts remain tied to their original revisions.

## Workstation evidence consistency

The [offline consistency checks](QUALITY-EVIDENCE-INTEGRITY.md) re-score retained synthetic answers and reject duplicate dataset/prompt runs. This prevents contradictory flags or silently overwritten failures from becoming local quality evidence. Original measurements and frozen review/policy remain unchanged. This does not authenticate reports or integrate the workstation policy into deployment enforcement.

## Final comparison provenance

Eighteen [serving-retention/CLI tests](SERVING-SOURCE-PREFLIGHT.md#retaining-serving-failures-and-partial-results) inject failures with mocked subprocess/GPU/load/recovery operations, including caller cancellation during observer cleanup. Run `python -W error::RuntimeWarning -m unittest discover -s tests -p test_serving_retention.py -v` and the existing 18 shared-writer/final-report tests. The startup masking case failed before the fix; fabricated pipeline values are not measured quality or recovery evidence.

Three [serving source-attribution tests](SERVING-SOURCE-PREFLIGHT.md) use disposable Git and controlled mocked startup failures. Run `python -W error::RuntimeWarning -m unittest discover -s tests -p test_serving_source.py -v`. They verify intended-source cleanliness, revision/fingerprint and drift detection; no load/restart or real-model quality samples are produced.

Fourteen [owned-runtime lifecycle tests](OWNED-RUNTIME-LIFECYCLE.md) mock creation/readiness/signals and assert default TERM/KILL wait bounds, retained unconfirmed-exit state and disappearance-race handling. Run `python -W error::RuntimeWarning -m unittest discover -s tests -p test_owned_vllm.py -v`. Separate `test_owned_spawn_cleanup.py` runs two real disposable POSIX CPU-child fixtures, proving TERM and forced-KILL exit/reaping in their dedicated groups; escalation uses explicitly shortened fixture waits. Earlier duplicate-start, cancelled-creation and missing post-kill deadline cases failed before their fixes. Neither suite measures GPU/inference recovery or proves arbitrary descendant cleanup.

Development failure retention has 14 temporary-file/mocked tests; the masking reproduction failed before the fix. Run `python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_retention.py -v` plus the existing 18 final-report tests for the shared writer. [Results scope and persistence limits](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts); no model or actual approval is involved.

Two disposable-Git [development source-attribution tests](DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution) first failed on a decoy policy and now pass with mocked runtime/hardware/evaluation. They verify retained revision/policy/fingerprint and actual source-drift detection; no quality sample or GPU measurement is added. Run `python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_source.py -v`.

Two [development preflight tests](DEVELOPMENT-PLAN-PREFLIGHT.md) check plan order/copying and side-effect-free refusal of 14 invalid plans. Run `python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_plan.py -v`. No model or real label approval is involved.

Source-root regression coverage uses two disposable Git tests and one mocked final-run test, without GPU inference or real review approval. Run `python -m unittest discover -s tests -p test_source_fingerprint_root.py -v` and the final report-retention tests. See [scope and limits](FINAL-QUALITY-PROVENANCE.md#source-checkout-binding).

The [final quality provenance controls](FINAL-QUALITY-PROVENANCE.md) verify cached files against the archived baseline before startup, record runtime/GPU metadata, and require matching before/after artifacts, frozen settings and successful execution. Metadata alone cannot authenticate a model or establish hardware isolation. Historical reports retain their original missing observations; held-out review and inference remain pending.

## Validation errors and stale approval

The [revalidation failure fix](VALIDATION-ERROR-REVOCATION.md) records unexpected evaluator errors as failed validations, clears the previous approval and preserves a sanitised audit event. Promotion requires successful revalidation. Revocation applies after the failed transaction commits; process termination and in-flight cross-replica reservation are separate concerns. The original failed regression is retained; SQLite and isolated PostgreSQL checks remain distinct from real-model acceptance.

## Cancellation during validation

The [evaluation cancellation follow-up](VALIDATION-CANCELLATION.md) attempts one durable failed-validation record before propagating cancellation, tolerates repeated cancellation during that write and preserves a newer replica decision. Storage failure is reported without claiming revocation. Process termination, cancellation outside evaluation and in-flight cross-replica reservation remain separate boundaries.

## Approval invalidation before revalidation

The [cross-replica startup fix](REVALIDATION-START.md) clears any earlier approval in the durable store before calling the evaluator, with a `validate_start` event and generation advance. This supersedes earlier notes that the prior approval remains available throughout evaluation. Clients must read actual generations; initial validation is unchanged. This is not an exclusive evaluation lease and does not change the frozen quality criteria.

## Paired bilingual error diagnostic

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

A separate [instrumented real-GPU startup/shutdown](WORKER-SEMAPHORE-TRACE-2026-12-11.md) at clean `c14443e` reached readiness with no inference calls. The hook passed a CPU positive control, then observed two registrations, one executor unregister and one progress-bar-lock tracker cleanup returning with the name absent. One warning remains; both scripts exited 0. This is diagnostic ordering/cleanup evidence, not new quality, serving latency or RTO acceptance.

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

[Cooperative backup copy deadline](BACKUP-COPY-BUDGET.md): unchanged parent remained blocked at the owned five-second watchdog; candidate direct-call timeout observed at 0.205494 s for a 0.15-second budget, with no destination or candidate residue and source state/audit unchanged. Explicit post-unlock retry passed. Related native selection: 64 tests / 24.125 s / two existing capability skips / no failures/errors. Six added methods cover actual contention and controlled-clock copy boundaries. Native ruff was unavailable (`No module named ruff`); configured lint remains a remote CI check. [Exact provenance](../evidence/backup-copy-budget-provenance-2026-12-21.json).

[Restore-copy control evidence](RESTORE-COPY-BUDGET.md): parent still waiting at the five-second owned watchdog; candidate direct call timed out at 0.217373 s with a 0.15-second budget, cleaned temporary copies and preserved source release-state/audit. Explicit retry passed structural checks. Eight added methods plus related controls: 78 tests / 20.566 s / no failures/errors / two existing capability skips. [Provenance](../evidence/restore-copy-budget-provenance-2026-12-21.json); configured lint is verified separately in CI.

[SQLite logical restore negative controls](SQLITE-RESTORE-INTEGRITY.md): all four injected approval/canary/audit/fingerprint mutations passed the unchanged parent flags and are blocked by the candidate. Seven added methods plus related controls: 85 tests / 22.410 s / zero failures/errors / two existing capability skips. Healthy quoted/typed/duplicate/sequence fixtures pass; no real-model or live-data corruption was exercised.

[Staging response controls](STAGING-RESPONSE-CONTRACT.md): twelve parent MockTransport cases yielded nine false passes and three AttributeError crashes; candidate reports twelve failed target flags without crashes. Final related selection: 92 tests / 22.995 s / zero failures/errors / two existing capability skips. Initial 13-test run had four HTTPX fixture-encoding errors, corrected to escaped JSON bytes and retained in provenance. No live identity or model endpoint was contacted.

[Staging intake controls](STAGING-EVIDENCE-INTAKE.md): parent synthetic records produced eleven false passing restore classifications and two AttributeError crashes. Candidate yields seven failed checks and six explicit input rejections, with no passed case. Eight added methods plus related selection: 100 tests / 24.305 s / no failures/errors / two existing capability skips. File reread/digest reclassification is advisory evidence handling, not gateway approval revocation.

[Implementation CI and failed switchback](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md): source `5fec940`, tested merge `d8db441`, all three unit suites 1,165 tests (4/4/7 skips), engineering coverage 80%. Engineering/PostgreSQL workflows pass; CPU workflow fails at restored-route serving (EN 11/12, AR 12/12), and promotion traffic blocks unavailable input. Archive hash/CRC checks and offline audit exits 0/0/2 are separate local evidence; retention-only head does not rerun CI.

[Early promotion capture controls](PROMOTION-ROUTE-FAILURE-CAPTURE.md) add four POSIX actual-function stub tests for the three omitted early route stages, passing exclusions, collector errors and scenario isolation. Native execution was unavailable during preparation; consult same-revision Linux CI on PR #19. These are synthetic software checks, with no new GPU or staging acceptance.
