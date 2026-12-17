# Real GPU quality and serving repeat — 11 December 2026

Measured source: **`7c8e6c993227b6029a39aabfe42b0c3336c26254`**. Window: 08:58:52–09:01:26 Dubai time (04:58:52–05:01:26 UTC). The owned local run completed within its external 600-second harness budget with unchanged source and completed measurement/finalization. **Quality release remains blocked.** Fresh held-out labels/inference remain pending at the owner's request. No model was promoted or deployed and no existing service was stopped or reconfigured.

[Raw report](../evidence/workstation-serving-2026-12-11.json) · [verification](../evidence/workstation-verification-2026-12-11.json) · [checksums/source provenance](../evidence/workstation-provenance-2026-12-11.json) · [blocked decision](../evidence/workstation-quality-decision-2026-12-11.json) · [paired errors](../evidence/workstation-quality-errors-2026-12-11.json).

## Comparable setup

| Input | Recorded configuration |
| --- | --- |
| Model/tokenizer | Qwen/Qwen2.5-3B-Instruct-AWQ; cached revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd` |
| Prompts | Baseline `task-routed`; frozen `bilingual-fewshot-v1`; no development successor substituted |
| Inference | AWQ, float16, vLLM generation config, seed 0, temperature 0, top-p 1, output 16, context 1,024, one active sequence, eager mode, GPU fraction 0.55 |
| Runtime/device | vLLM 0.34.0; RTX 3080 10,240 MiB; driver 610.88; Linux/WSL |
| Observed packages | Python 3.12.16, torch 2.14.0+cu132, transformers 5.22.2; full snapshot in preflight |
| Data | Existing exposed development, old holdout and workstation challenge; exact corpus/prompt digests retained per run |

[Preflight](../evidence/workstation-preflight-2026-12-11.json) matched cached model/config/tokenizer hashes, vLLM and hardware inventory to the original archive. Five samples observed at least 6,631 MiB free versus the configured nominal 5,632 MiB, with no driver-listed compute process. This reserved no capacity or exclusivity; other applications used device memory. [Postflight](../evidence/workstation-postflight-2026-12-11.json) confirmed unchanged model files/runtime metadata. Historical equality of every library setting cannot be established where the original report did not record it.

Baseline ran before candidate with fixed corpus order and warm caches. Background applications, order and checkpoint/sampling overhead limit timing comparisons. Cross-date timing differences are not attributed to a code optimization. No matched managed endpoint, attributable cost/energy or cheaper-private-serving claim is made.

## Offline repeat comparison — 12 December

The [recorded-repeat audit](../evidence/quality-repeat-comparison-2026-12-12.json) makes the original/repeat comparison reproducible without querying a model. It validates both exposed trace suites before comparing recorded inputs and retained outputs separately.

| Recorded dimension | Finding |
| --- | --- |
| Inference settings | All 13 known fields match, including quantisation, model revision, seed, generation settings and limits |
| Model/tokenizer inventory | All seven declared file byte counts/SHA-256 fingerprints match |
| Platform | Hardware description/driver, vLLM version and gateway transport match |
| Dataset/prompt comparisons | All three exposed corpora and both fixed variants validate: six dataset/variant comparisons |
| Quality outputs | 120/120 paired request positions completed in both runs with identical retained strings and exact-match flags |
| Source identity | Declared Git revisions and source fingerprints differ; both remain visible |
| Unestablished dimensions | Original Python/torch/transformers versions, full before/after runtime capture and hardware exclusivity |

There are **120 retained quality requests per run**, covering the same 60 case IDs / 30 annotated pairs with two variants. This audit adds zero model requests or independent examples. Matching recorded fields is not proof of identical code paths, worker authentication or full historical runtime equivalence. It reproduces the unsafe Arabic regression too; reproducibility does not make the candidate acceptable.

```bash
python -m rehearsal.quality_repeat
python -m unittest discover -s tests -p test_quality_repeat.py -v
```

The CLI has no report/dataset selector: it reads the fixed original/repeat archive filenames. Valid completion exits 0 **even if recorded inputs differ or output reproduction fails**; invalid/ambiguous evidence exits 2 with fixed stderr and no report JSON. This is a diagnostic, not a new release gate. Missing dimensions do not match each other by default. Comparison is type-aware: integer/float representation drift is flagged without proving a different engine behavior. Unknown settings prevent a complete known-schema match; duplicate artifact names and malformed inventories are refused.

Seven local tests pass in 1.985 s, with existing project lint passed. Tests modify synthetic copies to show that identical outputs cannot override missing/changed metadata, a changed wrong answer is visible despite unchanged match totals, and two matching incomplete requests do not count as reproduced quality. Order invariance, strict decoding, fixed exposed reads/no clients and output privacy are also checked. The full local suite was not rerun for this isolated new module; publication CI/full-suite skips and tested merge revision are recorded in draft PR #19.

[Exact source/test/shared-validator hashes, CLI replay and preservation ledger](../evidence/quality-repeat-provenance-2026-12-12.json) retain 67 prior artifacts/four frozen inputs and unchanged per-language/joint diagnostics and strict decisions. Output omits raw prompts/model text/free-form provenance and reports statuses/hashes; declared synthetic case IDs remain. This is not an anonymizer or independent authenticity check.

Latency, load, recovery and costs are deliberately not compared by this tool: shared-device use, fixed order and source/runtime limits prevent attributing cross-date timing changes to code. The frozen candidate/policy and pending independent review/final held-out inference are unchanged. Overall release remains blocked.

## Bilingual quality and regressions

| Exposed corpus | Cases/language | Baseline EN → candidate EN | Baseline AR → candidate AR |
| --- | ---: | --- | --- |
| Development | 9 | 9/9 → 9/9 | 9/9 → 9/9 |
| Old holdout, now regression data | 12 | 11/12 → 12/12 | 10/12 → 10/12 |
| Workstation challenge | 9 | 8/9 → 9/9 | 5/9 → 9/9 |
| Fresh held-out v2 | 30 reserved pairs | Pending | Pending |

All **120 quality requests completed**: 60 exposed case IDs in 30 English–Arabic pairs, each evaluated with two variants. All 120 output strings and exact-match flags are identical to the [December 7 report](../evidence/quality-serving-recovery.json). Repeating exposed cases adds reproducibility evidence, not independent quality samples or reviewer acceptance.

Candidate challenge citations and abstention-category cases remain 3/3 per language, with no losses on baseline-correct challenge cases. English recovers one challenge case; Arabic four. The old Arabic holdout still conceals an unsafe regression: citations improve 3/4→4/4 while required abstentions fall 2/2→1/2 (`holdout-uncertainty-02-ar`); answerable controls stay 2/2 and extraction 3/4. English recovers one old-holdout citation without regression. No prompt was tuned during this repeat.

Strict synthetic scoring and evaluator-supplied task categories do not establish representative document quality. Development abstentions have no answerable controls. Independent labels, OCR/layout/retrieval coverage and routing without oracle metadata remain dependencies. Frozen criteria remain challenge ≥8/9 per language with every citation/abstention correct and no challenge regressions; fresh ≥27/30 per language with all 10 citations and 10 abstentions correct; every comparison request completes. [Error definitions and limits](BILINGUAL-ERROR-ANALYSIS.md).

## Serving observations

Each profile sent 30 measured requests plus three warmups, alternating exposed English/Arabic questions. **120/120 load requests and 12/12 warmups completed**, separately from quality requests and restart probes. Repeated questions do not increase quality sample size.

| Variant | Concurrency | Completed | First delta p50 / p95 / p99 ms | Completion p50 / p95 / p99 ms | Successful req/s |
| --- | ---: | --- | --- | --- | ---: |
| Baseline | 1 | 30/30 | 63.079 / 78.079 / 78.922 | 106.800 / 145.530 / 152.662 | 9.025 |
| Baseline | 2 | 30/30 | 144.920 / 215.475 / 271.214 | 187.493 / 302.327 / 327.449 | 10.162 |
| Frozen candidate | 1 | 30/30 | 67.239 / 80.925 / 99.849 | 124.137 / 169.612 / 180.008 | 7.900 |
| Frozen candidate | 2 | 30/30 | 169.548 / 223.200 / 236.184 | 232.309 / 301.288 / 304.561 | 8.457 |

Candidate throughput is lower in both profiles. Completion p95 is higher at concurrency 1 and close at concurrency 2; one fixed-order run establishes no statistically meaningful latency advantage or production SLO. Repeated-question strict matches were baseline 22/30 and candidate 30/30 per profile, separate from request success.

During load, 29 device-wide samples had zero sampling errors, peak memory **8,958 MiB** and peak utilization 49%. Other applications contribute; this is not isolated model allocation or an exhaustive startup/restart peak.

## Recovery, cleanup and preserved service

| Trial | Observed unready → exact inference | Gateway unavailable polls | Local ≤60 s objective |
| --- | ---: | ---: | --- |
| 1 | 27.9569 s | 0 | Pass |
| 2 | 25.0660 s | 0 | Pass |

Only the owned worker was stopped/restarted; the temporary gateway stayed alive. Polling was 0.5 s with a 180 s observer timeout. This is controlled inference restart with cached weights, not gateway failover, node/zone loss, database restoration, forced-GPU-crash acceptance or full-service recovery. The 60 s objective is a local engineering target, not a production RTO. The forced-KILL branch has separately labelled [CPU fixtures](OWNED-RUNTIME-LIFECYCLE.md#confirming-exit-after-escalation).

The original dashboard's health and operations page returned HTTP 200 before/after: status-only checks, not continuous availability or same-process identity proof. All six server/engine PIDs found in owned logs were absent afterward; compute inventory was empty. This is not exhaustive descendant/resource verification. **Three shutdown logs emitted one leaked-semaphore warning each; those warnings remain unresolved.** Raw startup logs remain private locally. Completed finalization does not erase these warnings.

The [later warning investigation](SEMAPHORE-WARNING-2026-12-11.md) observed zero visible named resources and demonstrated a separate CPU warning followed by automatic cleanup. It narrows interpretation of the warning; it does not identify the actual GPU unregister cause or backfill missing semaphore identities into this run.

## Release ledger

The strict [offline compiler](../evidence/workstation-quality-decision-2026-12-11.json) returns **1 / block**. Pre/postflight observations remain separate; missing fields are not backfilled into the serving suite to force a pass.

| Compiler gate | Result and interpretation |
| --- | --- |
| `challenge` | Pass: candidate 9/9 each, required citation/abstention counts correct, no challenge regressions |
| `heldout` | Pending independent review/unmeasured; blocks final acceptance |
| `source_integrity` | Pass: captured unchanged measured source |
| `inference_settings` | Pass: frozen declared settings/types |
| `execution_completed` | Pass: serving attempt completed |
| `label_review_capture` | Fail/pending: real review remains pending; no approval invented |
| `baseline_prompt_identity` | Current rules agree with archive; fail because final-run startup-reference capture is absent |
| `generation_observations` | Fail: serving trace lacks final per-request telemetry/fresh matrix; not an observed token-budget violation |
| `baseline_artifacts` | Fail in final-run schema: reference/after fields absent; separate pre/postflight actually matched model hashes |
| `baseline_runtime_hardware` | Fail in that schema: `runtime_before` absent; preflight matched archived vLLM/hardware |
| `runtime_hardware_stability` | Fail in that schema: before/after envelope absent; separate runtime snapshots matched |

Hash equality does not authenticate measurements or replace independent review. Deployment enforcement, real-model staged canary/rollback, private identity/network checks, representative/off-host restore, full recovery, sustained-load SLOs and application/platform/operations acceptance remain open. [Exact staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

## Reproduce and verify

Use an isolated committed checkout at measured revision `7c8e6c993227b6029a39aabfe42b0c3336c26254`, locked dependencies and approved cached weights/runtime. Check headroom without stopping other workloads. Use a new runtime directory and unique output outside source. Keep the final held-out runner unexecuted while review is pending.

```bash
python -m rehearsal.workstation_serving \
  --vllm-executable /path/to/vllm-environment/bin/vllm \
  --model-dir /path/to/cached/3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd \
  --work-dir /existing/private-output/new-runtime-attempt \
  --output /existing/private-output/new-serving-attempt.json

# Offline only: expected exit 1/block, then diagnostic exit 0.
python -m rehearsal.quality_decision evidence/workstation-serving-2026-12-11.json
python -m rehearsal.quality_errors evidence/workstation-serving-2026-12-11.json
python -m unittest discover -s tests -p test_quality_errors.py -v
```

To mirror the external harness, wrap `await rehearsal.workstation_serving.run(args)` in `async with asyncio.timeout(600)` using those arguments. [Harness metadata](../evidence/workstation-harness-2026-12-11.json) records the budget/exit/raw-report hash. It is cooperative; cleanup/factory hangs or hard interruption remain limits.

Raw measurement bytes are preserved, with `.gitattributes` pinning evidence. Derived JSON is UTF-8/LF, indent 2 with trailing newline; compare replay semantically. [Provenance](../evidence/workstation-provenance-2026-12-11.json) lists exact data/frozen-input hashes and LF-normalized compiler/runner hashes. Targeted credential/path-marker checks found none in the publication set; that is not independent security acceptance. Old reports and unsuccessful experiments remain unchanged. Publication validation and CI are tracked in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).
