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

## Coverage and limits

The development corpus's abstention group has three required `UNKNOWN` cases per language and **zero answerable controls**. A system that always abstains could pass that group. The challenge adds one answerable abstention control per language; the old holdout has two per language. These small groups should remain visible alongside required abstentions, rather than reporting their combined score alone. Independent review of future acceptance labels must assess ambiguity, language equivalence and coverage before the pending final run.

There are 60 exposed case IDs in 30 English–Arabic pairs across these corpora. Evaluating both prompt variants produced 120 requests, not 120 independent quality examples. Reused templates, prompt tuning on exposed inputs and evaluator-supplied task categories limit generalization. No population accuracy interval or significance claim is made from this selected regression set. A 9/9 exposed result does not establish zero production error.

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

## Reproduce offline

```bash
python -m rehearsal.quality_errors evidence/quality-serving-recovery.json > work-bilingual-errors.json
python -m unittest discover -s tests -p test_quality_errors.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
```

The diagnostic exits 0 when valid evidence is analysed, **even when regressions exist**. Its output is not release authorization. Invalid evidence exits 2 without a diagnostic result. The final command is the separate quality decision: expected exit 1, exposed challenge passed, overall release blocked with independent held-out review pending and missing historical before/after provenance. Tests verify exact regeneration of the retained diagnostic, cohort denominators, hidden regression detection, order independence, malformed trace rejection, narrow format labels and exclusion of fresh data.

Diagnostic output omits prompts and raw model text but contains case IDs and declared provenance. Use the publishable synthetic archives; this is not an anonymizer or evidence authentication tool. No network/model call occurs. Frozen thresholds, prompts, datasets, review status and serving behavior are unchanged. [Original experiment](QUALITY-EXPERIMENT-2026-12-07.md) and [private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance) retain the open acceptance gates.

Local verification: 193 tests ran (192 passed, one isolated-PostgreSQL integration skipped). Five diagnostic tests and the existing lint gate passed. Separate archived quality replay still reports challenge passed and overall block with independent review pending. CI results are tied to the committed revision in PR #19.

## Retained CI continuity failure

The [Kubernetes caller timeout report](CI-CONTINUITY-FAILURE-2026-12-07.md) retains the failed CPU run after the offline error-analysis change: 81/82 requests completed and 40/41 pairs were correct, with one English client timeout and unchanged stable route/Pod. Root cause remains unresolved. A repeat retains the original timeout and continuity assertion; a green result cannot erase this observed failure.
