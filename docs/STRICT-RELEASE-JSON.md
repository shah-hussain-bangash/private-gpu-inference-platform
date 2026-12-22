# Unambiguous release-report JSON

## Defect and scope

Main `a6f175441ddb88dfa6e347464268d6a886499188` decodes release reports using ordinary json.loads. Duplicate object keys are silently collapsed to their last value, and NaN/infinities or overflowing float literals can survive decoding. A contradictory false/true exact_match pair can therefore appear as a single true result by the time the release assessment validates it.

This focused change copies the existing strict decoder from draft #19 at `1777c664f6f3a793294f0334b1aef238f66d8d84` (rehearsal/evidence_json.py blob `4eac3dcf258ef1a6aa35fc8ada4f70dd0bd914eb`). The release CLI uses it before assessment. Invalid-input errors are generic so they do not print report content, parser fragments or filesystem paths.

Duplicate decoded keys, including escaped spellings, are rejected at any object depth. Non-finite constants and finite-looking literals overflowing to infinity are rejected anywhere, including metadata not used by assessment. Valid Unicode JSON remains supported. The decision still binds the exact original report bytes through the existing input_report_sha256 field.

## Controls and reproduction

```sh
python -m unittest discover -s tests -p test_release_json.py -v
python -m unittest discover -s tests -v
```

Eight synthetic methods cover valid allow, valid block/exit 1, contradictory/escaped duplicate claims, duplicate case labels, nested duplicate metadata, five non-finite/overflow forms, malformed/invalid-encoding/non-object input and a missing-file error. Invalid evidence returns exit 2 and no decision output.

For the duplicate and non-finite controls, tests also run ordinary json.loads followed by the unchanged assessment function and observe allow before invoking the strict CLI and requiring rejection. This is a controlled decoder-plus-assessment comparison, not execution of the complete original-revision CLI. Valid passing and failing controls preserve allow/block decisions. It uses the public development fixture only; no held-out inference or label review occurs.

Expected full suite is 133 methods (125 main + eight). Actual counts, durations and skips belong in source-bound CI; no workstation/GPU execution is claimed.

## Boundaries

Only the direct release-report CLI decode/error path changes. The programmatic assess function still accepts already-decoded objects and cannot detect keys that a caller already discarded. Dataset loading, other JSON consumers, prompts, model configuration, scoring, summaries, category policies and frozen quality thresholds are unchanged. PR #26's separate Decimal comparison fix is not included or superseded.

This is syntax/representation validation, not report authenticity, provenance attestation, independent labels, intended deployment acceptance or a complete schema validator. Finite unique-key extra metadata remains compatible. The existing report read is not byte bounded; decoding/reserializing does not add a hard memory, nesting, CPU or wall-time guarantee.

Independent 30-pair review remains pending, final held-out inference stays paused and real-model/GPU, authorized NAWA and private-staging acceptance remain unaccepted. No software fixture pass establishes production readiness.
