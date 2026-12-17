# Optional application workload attempt journal

The standalone synthetic application workload command now accepts `--journal` for a new local JSONL file outside the source checkout. The parent source `96c2238d42c61a6dda14a20e03aec23b661eaf9b` retained ordinary request failures but had no optional cancellation journal. This is a new evidence capability, not a claim that old model measurements were repaired.

A header records a unique run ID, dataset digest, planned case count and LF-normalized source-file hashes. Each request has a flushed/fsynced start marker before submission and a sanitized result after collection. Records contain ordered sequence numbers and timestamps. The journal excludes prompts, expected/observed text, endpoint URLs, tokens, response bodies, arbitrary receipt/revision headers and exception messages. It keeps only case/category/language, outcome, HTTP status when known and match boolean.

On handled cancellation, `batch_cancelled` records attempts started, results recorded, observed completion/outcome counts and any in-flight case. Cancellation is re-raised; no next request or retry follows. `batch_interrupted` records other Python exceptions without copying their details. A normal `batch_finished` means collection ended, including any failed requests; it is not a quality pass. A start marker proves local intent, not server receipt. A case without a persisted result has an unknown server outcome and must not be counted as completed, safely cancelled or retried automatically.

Each record uses file flush/fsync. Failure to persist a header/start prevents subsequent submission; failure to persist a result prevents the next request. Journal I/O failure prevents a successful report return. If the cancellation terminal write fails, cancellation retains priority with a generic persistence-failure note. Existing files and source-checkout destinations are refused. Parent directories must already exist; no existing journal is resumed or overwritten.

## Scope and use

The standalone command and programmatic `run_workload(..., journal_path=...)` support this opt-in feature. The [optional release-cycle phase-journal setting](PHASE-WORKLOAD-JOURNALS.md) now allocates baseline/post-promotion or observation files in a new directory when explicitly selected. Journals are separate incident evidence, never promotion input or an independently authenticated acceptance record. Source hashes describe files read at journal initialization, not loaded-model/runtime attestation or ongoing source immutability.

Example for an already authorized synthetic local fixture, using a new output path each time:

```powershell
# An existing enrolled credential must already be available; do not replace credentials.
python -m rehearsal.workload_smoke --origin http://127.0.0.1:8000 --journal C:/approved-evidence/new-run.jsonl
```

This example was not executed against a live endpoint. Choose an existing restricted output directory outside the checkout. For evidence that must survive a WSL incident, use appropriate Windows-backed storage and separately validate that storage; this feature does not establish that prerequisite.

The [read-only journal inspector](WORKLOAD-JOURNAL-INSPECTION.md) now checks record structure and counters without modifying bytes. No recovery tool or automatic retry is supplied. Preserve original bytes. Missing terminal records, partial tails, failed persistence and unpaired starts are incomplete evidence. Abrupt process kill, WSL restart, host crash and power-loss durability were not tested; filesystem/directory durability and cancellation delivery cannot be guaranteed by flush/fsync calls alone. Cancellation before a header or start exists may leave no attempt record. No remote cancellation acknowledgement, global batch deadline or service-recovery acceptance is implied.

## Verification

Twelve new methods use owned temporary files, real local file writes and mocked HTTP: ordered completion, sanitized fields, pre-request visibility, cancellation after one result, unknown in-flight state, ordinary transport failure, existing-file/source-path refusal, header/start/result/terminal sync failures, unexpected exceptions and command-path plumbing. No endpoint/model/held-out dataset or serving process was used. No parent replay failure count is claimed for a newly added optional interface.

Final local selection: **50 tests / 2.162 seconds / one skip** (no isolated PostgreSQL service configured), Windows Python 3.14.8. The earlier compatibility-only selection passed 38 / 1.842 seconds / one skip; the initial journal selection passed 48 / 1.807 seconds / one skip. Final results include the expanded terminal-failure/exception cases.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_workload_journal test_workload_failure_accounting test_quality_cycle_inputs test_quality_rollback_confirmation test_enterprise_staging
python -m rehearsal.documentation_links
```

[Provenance](../evidence/workload-journal-provenance-2026-12-17.json) verifies **176 prior artifacts** and protected inputs. [Parent CI](../evidence/workload-failure-ci-49981824900.json) validates the preceding source. Current source/merge, CI conclusions and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No new model quality, load, recovery-time, GPU-memory or cost measurement was made. No inference/GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and overall release blocked. Historical failures and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
