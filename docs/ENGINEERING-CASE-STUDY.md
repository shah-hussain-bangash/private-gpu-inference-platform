# Engineering case study: bilingual quality and private-inference release controls

The [backup portability investigation](BACKUP-PUBLICATION-PORTABILITY.md) reproduced a read-only flush failure, verified writable-handle flushing on owned files, and preserved Linux directory-sync/no-overwrite checks. Receipts distinguish functional Windows copying from unverified directory persistence and ACL privacy rather than silently claiming equivalent durability.

The [durable replay-intent change](DURABLE-EVIDENCE-CHECKS.md) addresses a reproduced default restart gap without relying on a second revocation write. It preserves interrupted checks and couples promotion receipt consumption to the existing audit transaction. The trade-off is extra primary writes and conservative candidate fallback under contention; no throughput or production-availability gain is claimed.

A later [serving correctness investigation](STREAM-DELIVERY-DEADLINE.md) reproduced stalled clients retaining the only admission slot in two local limiter modes. Applying the existing response budget to all streams passes the five delivery controls and related serving selection. These are controlled ASGI faults; inference completion still does not prove client delivery. [Current remaining work](DEVELOPMENT-STATUS.md).

**Local portfolio prototype with historical real-GPU evidence; release and production acceptance remain blocked.** This case study describes recorded work, including unsuccessful results. It does not describe an accepted client deployment.

## Problem and contribution

Private document inference needs evidence that an answer selects the correct field, cites supporting material and abstains when support is missing. English and Arabic must each be assessed, while the serving system must preserve release decisions through errors and restarts.

I built an authenticated inference gateway and operator workflows, durable release state and generation fencing, bilingual evaluation and evidence retention. I investigated citation/abstention errors, compared prompt variants on a local GPU, and kept release blocked when quality, provenance or runtime readiness was insufficient. [Architecture](ARCHITECTURE.md) · [Evidence index](EVIDENCE-INDEX.md).

The local console uses synthetic CPU fixtures and SQLite. The enterprise design uses private workers, restricted identities, signed catalogs and shared PostgreSQL. Intended-deployment enforcement of the frozen quality policy remains an acceptance dependency. The offline compiler is a separate evidence tool; a console smoke review does not approve production traffic.

## Quality finding: an unchanged total hid an unsafe regression

The last successful real-model repeat was measured at `7c8e6c993227b6029a39aabfe42b0c3336c26254` on 11 December 2026. Baseline was `task-routed`; frozen candidate was `bilingual-fewshot-v1`. Both used the same recorded model/settings, with prompt rules as the comparison change.

| Exposed synthetic dataset | Baseline EN → candidate EN | Baseline AR → candidate AR |
| --- | --- | --- |
| Workstation challenge, 9 cases/language | 8/9 → 9/9 | 5/9 → 9/9 |
| Old holdout, now regression data, 12 cases/language | 11/12 → 12/12 | 10/12 → 10/12 |

Arabic old-holdout citations improved **3/4 → 4/4**, but required abstentions regressed **2/2 → 1/2**. A retained extraction miss also remained. Tracing case-level changes exposed the unsafe abstention behind the unchanged 10/12 total. I retained it in the release evidence. [Paired errors and case IDs](BILINGUAL-ERROR-ANALYSIS.md).

Across development, old holdout and challenge, all **120 quality requests completed**: 60 case IDs / 30 annotated bilingual pairs evaluated with two variants. Repeated outputs matched the original archive. These are small exposed sets with evaluator-supplied task categories; they establish neither independent translation/document quality nor natural-request routing. [Measured report and comparison limits](WORKSTATION-REPEAT-2026-12-11.md#bilingual-quality-and-regressions).

The later development prompts include a retained failed extraction tradeoff and a 60/60 exposed-case result. Those tuned successors do not replace the frozen candidate or its independent evaluation cycle. The separate 18-pair synthetic stress pack has unreviewed labels and no model comparison. [Development experiments](ARABIC-QUANTITY-DEVELOPMENT-2026-12-07.md) · [Development label packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md).

## Serving tradeoff and recovery scope

Recorded profile: Qwen2.5-3B-Instruct-AWQ, AWQ/float16, RTX 3080 10 GiB, vLLM 0.34.0, temperature 0, top-p 1, 16 output tokens, 1,024-token context, one sequence, eager mode and GPU fraction 0.55. Model revision, hashes and remaining settings are retained in the [workstation report](WORKSTATION-REPEAT-2026-12-11.md#comparable-setup).

| Short workload metric, concurrency 1 / 2 | Baseline | Frozen candidate |
| --- | --- | --- |
| Completion p95 | 145.530 / 302.327 ms | 169.612 / 301.288 ms |
| Successful throughput | 9.025 / 10.162 requests/s | 7.900 / 8.457 requests/s |

The four profiles completed **120/120 measured load requests plus 12 warmups**, separately from quality evaluation. Candidate throughput was lower in both profiles. Fixed order, warm caches and other applications limit attribution; this is no statistical speedup, production SLO or private-cost advantage. [Full percentiles and workload](WORKSTATION-REPEAT-2026-12-11.md#serving-observations).

Two owned worker restarts recovered exact inference after **27.9569 / 25.0660 s** from observed unready, with the temporary gateway live. Peak sampled device memory during load was **8,958 MiB**, including other applications. These are controlled process restarts with cached weights and 0.5-second polling, not gateway/database/full-service recovery or production RTO. Three semaphore warnings remain unresolved. [Recovery observations](WORKSTATION-REPEAT-2026-12-11.md#recovery-cleanup-and-preserved-service).

Separately, CPU/PostgreSQL/Kubernetes fixtures verify failing-candidate refusal, eligible-fixture promotion, persistence, fencing and rollback. Gateway-fault fixtures retain 26/28 completed attempts with two deliberate losses; the database restore fixture verifies 12 tables, four sequences and 11 rows. These controls do not establish real-model rollout or off-host/full-service recovery. [Evidence classes and limitations](EVIDENCE-INDEX.md#what-was-measured).

## Failure evidence and current decision

A later startup failed during cache allocation despite nominal GPU headroom. An instrumented attempt was then interrupted during a WSL restart, leaving no final report/cleanup receipt. Windows commit pressure was observed at 99.79%; the restart trigger and model-attributable memory remain unconfirmed. The dashboard was manually restored with its existing checkout/database. That manual action is separate from the timed worker-restart trials. [Incident and host investigation](WORKSTATION-INTERRUPTION-2026-12-11.md).

The latest complete failed-startup decision records two passed checks and nine non-passing/pending gates. Independent held-out labels/final inference, viable GPU startup with a validated host budget/supervisor, intended-deployment enforcement and private staging remain open. No private environment/access was supplied. A matched attributable cost comparison is also absent. [Every gate and exact dependencies](ACCEPTANCE-HANDOFF.md).

## Demonstration and interview discussion

Use the [local CPU console walkthrough](../README.md#run-the-local-cpu-demonstration) for fixture promotion/rollback. Reproduce evidence offline:

```bash
python -m rehearsal.workstation_audit
# Expected exit 1: verified consistency, release blocked.
python -m rehearsal.quality_errors evidence/quality-serving-recovery.json
python -m rehearsal.quality_repeat
```

The diagnostic commands make no model calls. Their successful completion does not approve labels or promotion. [Commands, tested revisions, CI and skips](LOCAL-VERIFICATION.md).

The engineering discussion is about per-language/category evidence, retained regressions, prompt-quality/throughput tradeoffs and distinct recovery failure domains. For a later freelance engagement, the scope would need client-approved data/review, an existing private environment, measured acceptance criteria and operator sign-off. This repository supplies a reviewable prototype and evidence, not a production hosting or cost guarantee.


[17 December acceptance checkpoint](ACCEPTANCE-CHECKPOINT-2026-12-17.md) consolidates source `2d7710f49375ff9969f697fa324e88690434eaf0`: three passing 990-test CI suites, exact skips and read-only gate replays. Internal historical consistency is verified while release remains blocked. Review stays 0/30 and final inference paused; no new model/serving/recovery acceptance is claimed.

The [backup contention investigation](BACKUP-COPY-BUDGET.md) reproduced a wait beyond the connection timeout, then added monotonic SQLite backup-progress checks and controlled cleanup. An actual temporary exclusive lock and deterministic multi-page/DONE cases distinguish contention handling from hard I/O deadlines. Successful local retry after unlocking establishes fixture correctness, not service recovery or production backup acceptance.

The [restore budget extension](RESTORE-COPY-BUDGET.md) separates a SQLite connection timeout from the backup API's retry loop and shares one deadline across two restore copies. Actual temporary contention demonstrates cleanup and explicit retry; controlled clocks catch a second-stage reset and late completion. These fixture observations are not service recovery or production acceptance.

The [SQLite restore investigation](SQLITE-RESTORE-INTEGRITY.md) showed that integrity/FK checks and three matching release columns could still accept lost approval/canary state or changed audit/fingerprint values. Typed logical comparison now makes the existing gate conservative, including equal-count corruption, duplicate rows and sequence-only changes. Faults are isolated synthetic mutations, separate from live recovery and production acceptance.

The [staging observer investigation](STAGING-RESPONSE-CONTRACT.md) separated syntactic role observations from answer quality: truthy arrays and permissive JSON could falsely pass, while non-object bodies crashed collection. Typed JSON/correlation checks now retain failed observations; legitimate aliases and coherent wrong answers remain compatible with separate model-quality gates. A failed fixture-encoding run is retained rather than presented as platform evidence.

The [downstream evidence-intake investigation](STAGING-EVIDENCE-INTAKE.md) found that strengthening collectors was insufficient while the advisory compiler ignored failed/new proof fields. Typed input contracts and shared scope/limits now block contradictory or legacy-only restore assertions. Historical artifacts remain; changed file proof changes its digest and advisory decision without claiming runtime approval revocation.
