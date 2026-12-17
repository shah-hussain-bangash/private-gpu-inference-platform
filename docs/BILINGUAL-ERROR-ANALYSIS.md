# Paired bilingual errors on exposed cases

This offline diagnostic replays [existing workstation GPU outputs](../evidence/quality-serving-recovery.json), measured at `8355e6889fd921fc8b55f594fbed9f34e282b1b4`. It adds no inference or independent labels. Baseline is `task-routed`; the frozen candidate is `bilingual-fewshot-v1`. Model/settings remain those recorded in the original artifact. [Machine-readable analysis](../evidence/bilingual-error-analysis.json) includes the exact input digest, corpus digests and source revision.

## An unchanged total conceals a regression

On the old exposed holdout, Arabic remains **10/12** for both variants. Paired outcomes are nine cases correct in both, one recovered citation, one regressed required abstention and one extraction miss in both.

| Arabic old-holdout group | Cases | Baseline strict matches | Candidate strict matches |
| --- | ---: | ---: | ---: |
| Extraction | 4 | 3 | 3 |
| Citation | 4 | 3 | 4 |
| Required abstention (`UNKNOWN` expected) | 2 | 2 | 1 |
| Answerable abstention controls | 2 | 2 | 2 |

The regressed case is `holdout-uncertainty-02-ar`. The retained extraction error is `holdout-number-02-ar`. The recovered Arabic citation is `holdout-source-04-ar`. English recovers `holdout-source-04-en`, moving from 11/12 to 12/12 with no regressions.

On the exposed challenge, English recovers one case (8/9 to 9/9), and Arabic recovers four (5/9 to 9/9), with no lost baseline-correct cases. Arabic baseline errors include a strict identifier-value mismatch, a supported citation withheld as `UNKNOWN`, a citation contract violation and an answerable abstention control withheld. No new result changes these counts.

## Joint English–Arabic correctness — 12 December

The [pair-level report](../evidence/bilingual-pair-analysis-2026-12-12.json) re-aggregates the same original exposed traces: **30 annotated bilingual pairs / 60 case IDs / 120 retained requests**, with zero new model requests. It counts a pair as jointly correct only when both language cases strictly match their labels. This is an additional descriptive view, not a new quality gate, model experiment or independent sample.

| Exposed corpus | Variant | Pairs | Both correct | EN only correct | AR only correct | Neither correct |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Development | Baseline | 9 | 9 | 0 | 0 | 0 |
| Development | Frozen candidate | 9 | 9 | 0 | 0 | 0 |
| Old holdout | Baseline | 12 | 10 | 1 | 0 | 1 |
| Old holdout | Frozen candidate | 12 | 10 | 2 | 0 | 0 |
| Challenge | Baseline | 9 | 5 | 3 | 0 | 1 |
| Challenge | Frozen candidate | 9 | 9 | 0 | 0 | 0 |

The old-holdout joint total stays **10/12**, yet `holdout-source-04` changes from neither language correct to both correct, while `holdout-uncertainty-02` changes from both correct to English only. The latter is the same unsafe required-abstention regression already retained above. Nine pairs stay jointly correct; `holdout-number-02` remains English only. Thus even an unchanged bilingual joint total conceals a recovered citation and a regressed abstention. The challenge recovers four joint pairs with no joint regressions; this does not turn exposed-data success into independent acceptance.

All requests in the measured source completed. The diagnostic also retains both-request completion counts and incomplete-pair counts; a synthetic test alters an archived copy to simulate one incomplete request and verifies that its pair remains in the denominator. That is a test fixture, not an observed new serving failure. `Neither correct` is not an independently adjudicated semantic cause and can include incomplete requests for other valid inputs.

```bash
python -m rehearsal.quality_pairs evidence/quality-serving-recovery.json
python -m unittest discover -s tests -p test_quality_pairs.py -v
```

The CLI first applies the existing strict trace/provenance/tally validation, accepts only exposed corpus identities, then pairs IDs by their validated language suffixes. JSON duplicate keys/non-finite values are rejected; invalid post-argument inputs exit 2 with no result JSON and sanitised errors. Valid analysis exits 0 even when regressions exist; it grants no release authority. Output omits prompt/output text and free-form suite provenance, but retains declared synthetic IDs and hashes. It is not an anonymizer or evidence authentication boundary.

Six local tests pass in 8.395 s, covering exact joint transitions, ordering, invalid traces/fresh-identity refusal, incomplete-request denominators, fixed exposed reads/no clients and CLI decoding/error privacy. Existing project lint passed. The full local suite was not rerun for this isolated new module; full publication CI/tested merge revision is recorded in draft PR #19. [Source/test/validator hashes and exact CLI replay](../evidence/bilingual-pair-provenance-2026-12-12.json) preserve 64 earlier artifacts/four frozen inputs and exact original error analysis.

Pairing follows annotated ID/category/answer equivalence, not independently reviewed English–Arabic semantic equivalence. No significance, population accuracy, production-quality or fresh held-out claim follows. Frozen prompts, thresholds, corpus, candidate and pending review are unchanged; overall release remains blocked.

## Coverage and limits

The development corpus's abstention group has three required `UNKNOWN` cases per language and **zero answerable controls**. A system that always abstains could pass that group. The challenge adds one answerable abstention control per language; the old holdout has two per language. These small groups should remain visible alongside required abstentions, rather than reporting their combined score alone. Independent review of future acceptance labels must assess ambiguity, language equivalence and coverage before the pending final run.

There are 60 exposed case IDs in 30 English–Arabic pairs across these corpora. Evaluating both prompt variants produced 120 requests, not 120 independent quality examples. Reused templates, prompt tuning on exposed inputs and evaluator-supplied task categories limit generalization. No population accuracy interval or significance claim is made from this selected regression set. A 9/9 exposed result does not establish zero production error.

The [separate synthetic development stress pack](BILINGUAL-DEVELOPMENT-STRESS.md) now targets these coverage gaps with answerable abstention controls and balanced annotated citation positions. Its 18 pairs are assistant-authored, unreviewed development data; neither structural checks nor heuristic failures establish model quality or replace the pending fresh comparison.

## Diagnostic definitions

The tool splits abstention tasks by the existing expected label, then reports denominators, completed requests, strict matches, output-contract categories and paired recoveries/regressions per language. It reuses the release comparison's strict trace validator: exact dataset/revision/prompt metadata, one result per case, consistent tallies and match flags re-scored from retained outputs. Duplicate runs, incomplete variant pairs, changed source and non-exposed corpora are rejected. Fresh held-out analysis is intentionally unsupported.

| Diagnostic | Meaning |
| --- | --- |
| `request_incomplete` | Request did not complete; kept in the denominator |
| `strict_format_variant` | Existing narrow wrapper/digit diagnostic recognizes the expected value; strict scoring still fails |
| `required_abstention_contract_violation` | `UNKNOWN` required, but another non-recognized output returned |
| `supported_answer_withheld` | A supported answer expected; exact `UNKNOWN` returned |
| `wrong_source_id` | Citation task returned a different `S`-number ID |
| `citation_contract_violation` | Other nonmatching citation output |
| `strict_value_mismatch` | Other nonmatching value |

These labels describe exact output contracts, not independently reviewed semantic causes. For example, an explanation containing an abstention can violate the output contract without proving the model asserted an unsupported fact. Formatting diagnostics do not relax any gate. Human error adjudication remains a limitation.

## Strict JSON at the diagnostic boundary

The `quality_errors` CLI now uses the same [finite, unique-key reader](../rehearsal/evidence_json.py) as the direct quality compilers. Duplicate decoded keys at any depth, non-finite constants and float overflow such as `1e999` are invalid even in unused metadata. Post-argument input/read/validation errors return **exit 2**, emit no diagnostic JSON and use a fixed message that omits raw exception content and private input paths. Normal argument-parser usage errors are outside this error boundary.

At pre-fix `040ef74226f8d49086bfb8aa60b026bfb1951d6f`, three [CLI regression tests](../tests/test_quality_error_json_cli.py) recorded seven failed assertions: six malformed variants returned exit 0 instead of rejection, and one missing-file error disclosed a private fixture path. The valid archived result already matched its reference. These are diagnostic input/privacy defects, not a demonstrated release/promotion bypass; this command has never provided release authority.

The corrected tests reject those inputs and preserve the valid [archived diagnostic](../evidence/bilingual-error-analysis.json) semantically, including its input digest, per-language/cohort counts and unsafe Arabic abstention regression. Valid analysis still exits **0 even when errors/regressions exist**. [Failure and verification ledger](../evidence/quality-error-json-boundary-2026-12-11.json) records exact source/test hashes and local results.

```bash
python -m unittest discover -s tests -p test_quality_error_json_cli.py -v
```

For the pre-fix reproduction, copy only this test into a disposable checkout of the recorded revision. It reads retained exposed evidence and writes malformed variants only in its own temporary directory. No model/held-out request or label approval occurs. The in-memory `analyse` API still receives Python objects and cannot recover duplicate keys discarded by an upstream decoder. This change adds no resource/file-size limit, semantic adjudication, evidence authentication or private-document anonymization; valid declared provenance/case IDs remain in output. Frozen policy, prompts, labels and live serving/release behavior are unchanged.

## Reproduce offline

```bash
python -m rehearsal.quality_errors evidence/quality-serving-recovery.json > work-bilingual-errors.json
python -m unittest discover -s tests -p test_quality_errors.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
```

The diagnostic exits 0 when valid evidence is analysed, **even when regressions exist**. Its output is not release authorization. Invalid evidence exits 2 without a diagnostic result. The final command is the separate quality decision: expected exit 1, exposed challenge passed, overall release blocked with independent held-out review pending and missing historical before/after provenance. Tests verify exact regeneration of the retained diagnostic, cohort denominators, hidden regression detection, order independence, malformed trace rejection, narrow format labels and exclusion of fresh data.

Diagnostic output omits prompts and raw model text but contains case IDs and declared provenance. Use the publishable synthetic archives; this is not an anonymizer or evidence authentication tool. No network/model call occurs. Frozen thresholds, prompts, datasets, review status and serving behavior are unchanged. [Original experiment](QUALITY-EXPERIMENT-2026-12-07.md) and [private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance) retain the open acceptance gates.

Local verification: 193 tests ran (192 passed, one isolated-PostgreSQL integration skipped). Five diagnostic tests and the existing lint gate passed. Separate archived quality replay still reports challenge passed and overall block with independent review pending. CI results are tied to the committed revision in PR #19.

## Prompt-only shortcuts on exposed data — 11 December

The [shortcut diagnostic](../rehearsal/quality_shortcuts.py) performs no inference. Five fixed functions see only each raw prompt, without the evaluator's category prefix, case ID, language or gold label. Existing labels/categories are used afterwards for exact scoring and cohort reporting. The [aggregate report](../evidence/exposed-shortcut-analysis-2026-12-11.json) records corpus byte hashes and matched case IDs, omitting prompts, labels and generated strings. There are **60 exposed case IDs / 30 bilingual pairs**, reused for **300 deterministic predictions and zero model requests**.

Each cell below is strict matches / cases, English then Arabic; these are shortcut results, not baseline/candidate model scores.

| Prompt-only rule | Development | Old holdout, exposed | Challenge, exposed |
| --- | --- | --- | --- |
| Always `UNKNOWN` | 3/9 · 3/9 | 2/12 · 2/12 | 2/9 · 2/9 |
| First digit run | 0/9 · 0/9 | 1/12 · 0/12 | 1/9 · 1/9 |
| Last digit run | 0/9 · 0/9 | 1/12 · 2/12 | 1/9 · 1/9 |
| First bracketed source | 1/9 · 1/9 | 2/12 · 2/12 | 1/9 · 1/9 |
| Last bracketed source | 1/9 · 1/9 | 1/12 · 1/12 | 0/9 · 0/9 |

Always-abstain passes **all seven required abstentions per language** across these exposed corpora, including development's 3/3, while withholding **all three answerable abstention controls per language**. Development has no answerable control at all. A perfect required-abstention subgroup score alone therefore cannot establish selective abstention. It still fails the overall challenge; no release threshold changed.

First-source selection gets 2/4 old-holdout citations per language without checking support. This demonstrates some positional credit, not proof that the model uses that shortcut. Digit rules deliberately select literal Unicode decimal digit runs (normalised to ASCII), including record/source IDs and parts of decimals. For `holdout-uncertainty-04`, first-digit selection matches English, whereas last-digit selection matches Arabic: the same answer appears in different positions relative to the lot identifier. This measures prompt-layout sensitivity, not an English/Arabic model-quality difference.

These five hand-chosen rules are not a complete leakage or contamination audit and their poor overall scores do not prove generalisation. The task-routed model evaluation still receives gold task categories; this diagnostic neither implements nor validates real request routing. Human semantic review is absent. A separately reviewed future evaluation cycle should counterbalance source/number positions, include answerable abstention controls, and exercise real task routing. Do not retarget, tune on or change the existing fresh held-out set, candidate freeze or pending review.

```bash
python -m rehearsal.quality_shortcuts
python -m unittest discover -s tests -p test_quality_shortcuts.py -v
```

The CLI has no dataset/path selector: it loads only the fixed three exposed filenames and checks their declared identities and cross-corpus case-ID uniqueness. Exit 0 means diagnostic completion, even for shortcut matches; invalid input exits 2 with a sanitised message. This is a workflow guard, not a security boundary against code/data replacement. Six synthetic/exposed-data tests cover predictor inputs, missing tokens, strict matching, answerable controls, fixed inventory/held-out identity refusal, private-error exclusion and gold-label changes that cannot alter predictions. [Exact source/test hashes and verification](../evidence/exposed-shortcut-provenance-2026-12-11.json) bind this report to its implementation. No quality/serving/recovery measurement, threshold change, independent label approval or promotion occurred.

## Task-routing cues and oracle-prefix assumptions — 12 December

`rehearsal.quality_routing` is an offline audit of the fixed three exposed corpora. The current evaluator constructs each request using `prefixes[case['category']] + case['prompt']`: the annotation selects instructions before any model call. A category is task metadata, not the expected answer. A known-task application workflow may legitimately supply it; this audit does not invalidate the retained conditional model comparison or claim answer leakage.

The diagnostic cue detector sees **only raw prompt text**. It selects citation for literal English `source ID` or Arabic `رمز المصدر`/`رمز مصدر`, otherwise abstention for literal `UNKNOWN`, otherwise extraction. These hand-chosen rules are diagnostic, not a production router. Task annotations are consulted afterwards for category/prefix matching; expected answer strings are never used by the detector or this scorer.

The cues match all **30/30 English and 30/30 Arabic** exposed category annotations and select the identical prefix to oracle routing for both frozen variants. Therefore running those same exposed templates through this cue detector would not test different instruction selection; a repeated model run would not add independent routing evidence. No model request was made.

Sixteen author-defined stress/control fixtures (eight English–Arabic pairs) deliberately separate task instructions from quoted cue words, omit stock output cues, or combine cues. Three pairs are positive controls and five target known failure modes. The detector matches **3/8 per language**. These are selected diagnostic cases with author-defined task intent, no independent review and no model answer labels. They estimate neither real routing prevalence nor English/Arabic model accuracy.

Baseline `task-routed` has two distinct instruction prefixes because extraction/abstention share one; frozen `bilingual-fewshot-v1` has three. In the stress fixtures, baseline prefix identity matches oracle selection on 5/8 per language while the frozen candidate's prefix identity matches on 3/8. **These are instruction-identity counts, not baseline/candidate quality scores.** Across 120 symbolic alternate-category choices on the exposed cases, 40 wrong baseline categories retain the same prefix; every wrong candidate category changes it. This is current prefix structure, not a measured causal answer effect or evidence that either variant is more robust under real routing errors.

```bash
python -m rehearsal.quality_routing
python -m unittest discover -s tests -p test_quality_routing.py -v
```

The CLI has no dataset/path selector, loads no fresh held-out corpus/review, makes no model/network request, and changes no serving/evaluation/release path. Output omits raw prompts/answer values while retaining declared synthetic case IDs and hashes; it is not an anonymizer. AST recognition records the current direct prefix-selection shape/source hash, not runtime tracing or historical wire-payload authentication. Exit 0 means diagnostic completion even with stress mismatches; invalid inputs exit 2 with sanitised stderr and no diagnostic JSON. Existing frozen prompts, labels, thresholds, pending review and model scores remain unchanged.

The [retained report](../evidence/routing-cue-analysis-2026-12-12.json) and [provenance](../evidence/routing-cue-provenance-2026-12-12.json) bind the inspected implementation/test/evaluator bytes at clean revision `ca7a8c8`, three exposed corpus hashes, six historical run rule hashes and 60 preserved older artifacts/four frozen inputs. The ledger distinguishes inspected worktree hashes from committed blob hashes: unchanged `evaluate.py` has Windows CRLF locally and LF in Git; new diagnostic/test bytes match both. Historical paired error analysis replays exactly; overall block is unchanged. Eight targeted tests pass after correcting an initial duplicate-prediction failure; full local regression ran 424 tests in 188.999 s (423 passed, one isolated-PostgreSQL skip), with project lint passed. This initial development failure is retained in the ledger, without inventing a committed revision for its uncommitted source.

For future application acceptance, either document how the real caller knows the task category, or separately review/evaluate routing on natural and ambiguous requests. Do not alter the agreed pending held-out set or retarget its labels to this cue rule. Independent routing semantics, historical payload attestation and causal model impact remain unmeasured. The unsafe Arabic old-holdout abstention regression remains intact and overall release stays blocked.

## Strict dataset decoding before scoring — 12 December

The shared `load_dataset` boundary previously used permissive JSON decoding: duplicate decoded keys selected the last value, and non-finite values could remain in otherwise ignored metadata. Malformed root/case shapes also escaped through inconsistent exception types. A raw-byte checksum alone does not establish one unambiguous JSON interpretation. Frozen-file digests and label-review gates were already separate controls; this finding is not evidence that a retained corpus was corrupt or that those gates were bypassed.

Dataset loading now reuses the existing strict decoder, rejecting duplicate keys (including escaped aliases), NaN/infinities and float overflow at any depth. Explicit structure checks require an object, nonempty dataset name, nonempty case list and string ID/language/category/prompt/answer fields. Existing coverage, unique-ID and matching English–Arabic category/answer checks remain. JSON/schema failures stop before scoring or model requests. Valid strings are not trimmed or normalised; the hash remains over original bytes. Finite extension metadata remains allowed. This is not label correctness, dataset authentication or a file-size/depth resource guarantee.

```bash
python -m unittest discover -s tests -p test_dataset_boundary.py -v
python -m unittest discover -s tests -v
ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
```

Six synthetic tests cover duplicate decoded keys, non-finite nested metadata, invalid shapes, valid byte/string preservation, intact-pair enforcement and early request refusal. The pre-fix run retained 12 subtest failures/14 errors across six methods; after the change all six pass. Full local regression ran 430 tests in 190.678 s (429 passed, one isolated-PostgreSQL skip); project lint passed. [Verification and exact source hashes](../evidence/dataset-json-boundary-2026-12-12.json) retain 62 prior artifacts/four frozen inputs and exact historical paired-error replay. The old routing report remains a historical snapshot: only current evaluator source hash/selector line change; its counts, prompt rules and all other fields reproduce unchanged. Windows worktree/Git source hashes are listed separately.

No corpus, prompt rule, quality threshold, pending independent review or serving behavior changed. No new model-quality, load, recovery or cost measurement occurred; overall release remains blocked. The fresh held-out run remains pending.

## Retained CI continuity failure

The [Kubernetes caller timeout report](CI-CONTINUITY-FAILURE-2026-12-07.md) retains the failed CPU run after the offline error-analysis change: 81/82 requests completed and 40/41 pairs were correct, with one English client timeout and unchanged stable route/Pod. Root cause remains unresolved. A repeat retains the original timeout and continuity assertion; a green result cannot erase this observed failure.
