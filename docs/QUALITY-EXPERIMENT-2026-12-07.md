# Bilingual quality and reliability evidence — 7 December 2026

This is the original measurement narrative. Publication statements describe that measurement stage, before later GitHub review work. Use the [evidence index](EVIDENCE-INDEX.md) for subsequent software/fixture verification, permanent replay inputs and current open gates; the measurements below keep their original revisions and scope.

## Decision and provenance

**BLOCK.** The candidate passes the exposed challenge, but independent held-out review and final evaluation remain pending at the owner's request. No real-model release was promoted. Production acceptance is not established.

Source, repository instructions, tests, production documentation and historical reports were inspected first. GitHub main was `a6f175441ddb88dfa6e347464268d6a886499188`; the preserved local dashboard was `36d60dd4358ba3f33793c38be28e61fa6c262a49`. Work used an isolated checkout. No push, merge, external deployment, cloud provisioning, credential change or unarchiving occurred.

GPU and CPU acceptance tested **8355e6889fd921fc8b55f594fbed9f34e282b1b4**, with unchanged source during both runs. Early development reports identify starting HEAD `36d60dd` and uncommitted source SHA-256; they are development evidence, not clean-commit reproductions. Follow-up `7202884` preserves frozen artifact bytes across Git line-ending conversion and also requires baseline requests to complete. Model, candidate prompt, policy and fresh corpus bytes did not change.

## Existing failure and targeted changes

The 5 December challenge completed 72/72 requests across four prompts. Baseline scored EN 5/9, AR 2/9; v1 8/9, 4/9; v2 7/9, 4/9; task-routed 8/9, 5/9. All failed the promotion gate. The earlier 4 December archive is transcript-derived and separate from the machine-produced replay. [Initial audit](../evidence/quality-initial-audit.json).

| Reproduced task-routed miss | Expected → observed | Error |
| --- | --- | --- |
| fresh-supplier-ar | VN-48 → 48 | Lost identifier prefix |
| fresh-inspection-en | S46 → S71 | Unsupported citation |
| fresh-inspection-ar | S46 → UNKNOWN | Supported fact withheld |
| fresh-approval-ar | S64 → F | Value returned instead of source ID |
| fresh-confirmed-ar | 76 → UNKNOWN | False abstention despite agreeing evidence |

Baseline categories: EN extraction 3/3, citation 2/3, abstention 3/3; AR 2/3, 1/3, 2/3. Citation validity requires the exact record, field and value. Abstention cases include both unresolved evidence and answerable controls.

Historical structured-citation model replay accepted 1/3 supported EN claims and 0/3 AR, withholding 4/4 unresolved claims. A deterministic resolver given reviewed structured facts scored 6/6 supported and 4/4 unresolved. Its result is not raw-model document extraction quality.

The retained `procurement-bilingual` experiment added domain instructions but regressed development to 5/9 each language and challenge to EN 6/9, AR 5/9. Bracketed citations, explanations hitting the 16-token cap and false abstentions persisted. [Failed experiment](../evidence/quality-development-experiments.json).

Selected `bilingual-fewshot-v1` adds bilingual examples of complete identifiers, supporting source selection and agreeing versus conflicting evidence. Examples use unrelated generic values and explicitly do not supply evidence for the next case. Strict output requirements are preserved. [Selection experiment](../evidence/quality-fewshot-experiments.json).

The candidate was frozen before creating the fresh set and has not been tuned on fresh responses. The freeze's phrase “two Arabic misses retained” describes the count remaining; specifically **one old extraction miss persisted and one new abstention regression appeared**. This case-level correction preserves the original freeze bytes.

## Comparable configuration and policy

| Input | Recorded value |
| --- | --- |
| Model and tokenizer | Qwen/Qwen2.5-3B-Instruct-AWQ; revision 3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd |
| Quantisation / dtype | AWQ / float16 |
| Baseline / candidate | task-routed / bilingual-fewshot-v1 |
| Generation | temperature 0, top-p 1, seed 0, generation-config vllm, max output 16 |
| Capacity | context 1024, max active sequences 1, memory fraction 0.55, eager mode |
| Runtime / hardware | vLLM 0.34.0; RTX 3080 10240 MiB; driver 610.88; WSL/Linux |
| Integrity | SHA-256 for cached weights/tokenizer/config in reports; offline-only model access |
| Scoring | Strict exact match; formatting diagnostics do not replace strict scoring |

[Policy](../evaluation/workstation-quality-policy-v1.json), [candidate freeze](../evaluation/candidate-freeze-v1.json) and reports bind prompt rules, datasets and source. Development checks actual tokenizer prompt length plus reserved output; development reports include generation usage and finish reasons. Separate HTTP serving reports record outcomes/raw synthetic outputs without generation-token accounting.

Owner-agreed final criteria: challenge at least 8/9 EACH language, all 3 citations and 3 abstentions correct EACH, no loss on baseline-correct challenge cases; fresh set at least 27/30 EACH language, all 10 citations and 10 abstentions correct EACH. Both variants' requests must complete. Thresholds were not relaxed.

## Committed paired comparison

| Data role | n per language | Baseline EN → candidate EN | Baseline AR → candidate AR |
| --- | --- | --- | --- |
| Development | 9 | 9 → 9 | 9 → 9 |
| Old holdout, exposed regression | 12 | 11 → 12 | 10 → 10 |
| Exposed challenge | 9 | 8 → 9 | 5 → 9 |
| Fresh held-out v2 | 30 planned | Pending | Pending |

All 120 paired quality requests completed. All five challenge misses recovered with no challenge regressions. Candidate extraction, citation and abstention each scored 3/3 in each language.

Old holdout `holdout-source-04-en` and `holdout-source-04-ar` recovered. **holdout-uncertainty-02-ar regressed from correct UNKNOWN to unsupported 260.** `holdout-number-02-ar` still returned 230 instead of 184. This candidate is not accepted for general document use. [Raw paired report](../evidence/quality-serving-recovery.json).

## Held-out review and evaluation weaknesses

Fresh v2 has 30 bilingual pairs: 10 extraction, 10 citation, 10 abstention. It covers field/record selection, complete identifiers, Arabic-Indic digits, exact source support, drafts/omissions, five unresolved and five answerable abstention controls per language, scoped conflicts and explicit supersession. A fixed seed varies source IDs/order. Prompts are disjoint from exposed sets, but repeated templates and shared task families remain limitations.

SHA-256: `e3e7b739df6ee42522704f35221ee50c33497078047bdbbc95ccc2858776bbfa`.

The coding agent authored labels. Independent English–Arabic equivalence, answer and ambiguity review **has not occurred**. The owner explicitly kept final evaluation pending. Review status remains pending; tests verify zero model starts and zero inference calls while pending. The JSON review record is an auditable assertion, not signed human authentication.

The old holdout/challenge are exposed to tuning and now regression sets. Small synthetic samples do not establish production quality. No OCR, layout, retrieval, open-ended grounded answers or actual application traffic is tested. Category routing comes from evaluator metadata, so task classification is not validated. Separate formatting and semantic failures; retain unsafe acceptance and false-abstention counts. No statistical production-quality claim is warranted.

## Serving and recovery

Separate owned Uvicorn gateway over HTTP to real owned vLLM. Each of four profiles uses the same 30-request plan: 15/language, 10/category, 3 excluded warmups, concurrency 1 or 2. Questions repeat exposed cases. Baseline ran first; order was not randomized and there were no independent-session replications or uncertainty estimates. Nearest-rank p99 with n=30 is the maximum observation. This is a bounded short check, not sustained-load or saturation evidence; token/s was not measured.

| Prompt | Concurrency | Completed | First delta p50/p95/p99 ms | Completion p50/p95/p99 ms | Successful req/s |
| --- | --- | --- | --- | --- | --- |
| task-routed | 1 | 30/30 | 78.36 / 145.31 / 204.132 | 153.645 / 208.261 / 249.818 | 6.376 |
| task-routed | 2 | 30/30 | 168.255 / 241.183 / 249.971 | 227.792 / 317.68 / 335.519 | 8.535 |
| bilingual-fewshot-v1 | 1 | 30/30 | 88.056 / 152.776 / 159.97 | 167.662 / 276.6 / 301.803 | 5.478 |
| bilingual-fewshot-v1 | 2 | 30/30 | 188.22 / 315.251 / 472.31 | 260.051 / 481.136 / 549.169 | 7.189 |

All 120 measured and 12 warmup requests completed. Baseline repeated-question exactness was 22/30/profile, candidate 30/30; repeats do not increase independent quality sample size. Candidate completion p95 increased approximately 33% at concurrency 1 and 51% at concurrency 2.

GPU: 38 device-wide samples approximately every 0.5 s, zero sampling errors; peak memory 8227 MiB, peak utilization 47%; pre-profile device memory 7952 MiB. Other applications contribute, so this is not isolated model allocation. Sampling can miss peaks. No cost or energy comparison was performed.

Two trials stopped only the owned vLLM process group, observed readiness 503 with gateway health live, restarted cached weights on the same port and required an exact completed English probe. Unready-to-success was **25.6624 s / 26.1293 s**, within the predeclared local 60 s engineering objective. Poll interval 0.5 s. This is not a production SLO or bilingual post-recovery acceptance. Initial startup was about 39.5 s; restart startups 25.1/25.6 s. Shutdown logged one leaked semaphore warning; owned processes exited and were stopped.

Gateway failover, database restoration, node/zone loss and full service recovery were not exercised by this GPU run. The original dashboard remained HTTP 200 after the drill.

## Release controls and gate ledger

The [separate CPU fixture](../evidence/quality-release-fixtures.json) proved an Arabic citation miss (11/12) blocks promotion, passing 12/12 per language allows promotion, stale generations are rejected, next persists after disposable gateway restart, rollback restores stable, and audit records validate/validate/promote/rollback. These aliases are deterministic fixtures, not real model Git revisions. Historical Kubernetes and remote enterprise rehearsals remain distinct.

| Gate | Result |
| --- | --- |
| Original task-routed challenge | Fail: citation and Arabic quality |
| Procurement prompt experiment | Fail |
| Frozen candidate exposed challenge / no regressions | Pass |
| Source unchanged / paired requests complete | Pass |
| Independent labels / final held-out quality | Pending; blocks |
| Overall workstation quality | **Block** |
| CPU promotion, persistence, rollback | Pass, fixture scope |
| Bounded serving | 120/120 complete; no capacity SLO agreed |
| Two owned inference restart trials | Pass local <=60 s objective |
| Private staging / enterprise acceptance | Pending |
| Private-versus-managed cost advantage | Not measured |

The offline policy emits evidence; it does not change live routes. Integrating this policy into deployment enforcement and proving real-model canary/rollback remain staging requirements.

## Reproduce

Use a committed isolated Linux/WSL checkout, locked dependencies and pinned verification tools. Store output/cache outside source. Reuse only approved cached weights. No downloads, cloud resources or existing service interruption are needed by the runners.

```bash
python -m pip install --require-hashes -r requirements-enterprise.lock.txt
python -m unittest discover -s tests -v
python -m rehearsal.local_acceptance > ../release-fixtures.json
python -m rehearsal.workstation_serving \
  --vllm-executable /path/to/vllm-environment/bin/vllm \
  --model-dir /path/to/cached/3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd \
  --work-dir ../owned-serving-runtime --output ../serving-recovery.json
python -m rehearsal.quality_decision ../serving-recovery.json > ../quality-decision.json
# Exit 1 expected while held-out review/run remains pending.
```

Development mode accepts only exposed corpora. Its [complete-plan preflight](DEVELOPMENT-PLAN-PREFLIGHT.md) rejects fresh/unknown datasets, unknown variants, empty plans and repeated selections before metadata/runtime work, including direct callers. Valid requested order is preserved. Final mode requires independent approval of the exact 30-pair corpus and a clean checkout BEFORE starting a model. Keep it unexecuted while review is pending. After actual review, record reviewer/reference/time/count in `evaluation/heldout-review-v2.json`, retain the exact dataset hash and commit. Corrections require a versioned, re-reviewed corpus. Prompt tuning after held-out responses requires a new untouched set and evaluation cycle.

```bash
# FUTURE ONLY, after independent review and return to the pending run:
python -m rehearsal.workstation_final \
  --vllm-executable /path/to/vllm-environment/bin/vllm \
  --model-dir /path/to/cached/model \
  --work-dir ../owned-final-runtime --output ../final-quality-attempt-001.json
```

Pending review causes exit 2. Do not edit the manifest to bypass the pending decision. [Verification and CI](LOCAL-VERIFICATION.md) · [Staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

For a later authorized attempt, use a unique output filename in an existing directory outside the source checkout. The runner persists a blocked pre-start checkpoint before runtime construction and rechecks source integrity. Failure to save it blocks startup; success does not reserve disk space or guarantee the final save. Reusing an output filename replaces that earlier report with the new checkpoint. See [report preflight and limits](FINAL-QUALITY-PROVENANCE.md#report-destination-preflight).
