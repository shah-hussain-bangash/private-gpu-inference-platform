# Workstation quality evidence consistency

The [direct CLI JSON boundary](FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries) also rejects duplicate object keys and non-finite values before the workstation/general release compiler sees a Python object. This byte-decoding check is separate from the duplicate dataset/prompt-run check below. Existing valid archived decisions remain unchanged.

The workstation decision now re-scores retained synthetic answers against frozen expected answers using the evaluator's existing surrounding-whitespace-only normalization. A completed request requires a text trace. An incomplete request may retain null and can never match. Missing traces, non-text answers and contradictory match flags are invalid evidence. Case inventory, tallies, dataset hashes, prompt hashes and revision checks still apply.

Previously, internally consistent flags and totals could disagree with retained outputs without rejection. Also, duplicate dataset/prompt runs silently selected the last result. Duplicate keys now fail in either order, including identical duplicates. Keep attempts in separate complete suites with their individual decisions; a failed attempt must not disappear behind a later pass.

These checks establish consistency, not authentication. An actor who can rewrite outputs and flags together can still fabricate evidence. Preserve original artifacts, access controls, trusted CI provenance and independent review. This offline scorer does not change live gateway release state or enforce deployment policy. Synthetic traces are required only for workstation comparison; general release-gate reports and private-endpoint tracing restrictions are unchanged.

## Reproduce without running a model

```bash
python -m unittest discover -s tests -p test_workstation_quality.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
```

The first command uses deterministic protocol fixtures and replays archived local GPU evidence. Tests check changed outputs with unchanged flags/counts, missing/null/non-text completed outputs, whitespace handling, correctly recorded wrong answers, duplicate runs in both orders, invalid CLI input, archived dataset bytes and the pending-review guard before model startup.

The second command replays an existing real-model artifact without inference. Expected exit: **1**, exposed challenge passed, held-out gate **pending-independent-review**, overall **block**. Challenge English/Arabic scores remain baseline **8/9 and 5/9**, frozen candidate **9/9 and 9/9**. Fresh held-out results remain pending. Exit **2** indicates invalid evidence and emits no decision. Exit **0** indicates passing local quality criteria, not production acceptance.

No threshold, prompt, label, candidate freeze or review manifest changed. No fresh held-out inference, serving measurement or recovery drill was performed for this change. [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) records revision-specific CI. [Private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance) remain open.

Local verification for the consistency change: 173 tests ran in the existing WSL environment (172 passed, 1 skipped); the project lint gate passed. Archived GPU replay returned the expected block (exit 1). These are software/replay results, not new GPU measurements. GitHub CI checks the committed revision separately.

## Final comparison provenance

The [final quality provenance controls](FINAL-QUALITY-PROVENANCE.md) verify cached files against the archived baseline before startup, record runtime/GPU metadata, and require matching before/after artifacts, frozen settings and successful execution. Metadata alone cannot authenticate a model or establish hardware isolation. Historical reports retain their original missing observations; held-out review and inference remain pending.
