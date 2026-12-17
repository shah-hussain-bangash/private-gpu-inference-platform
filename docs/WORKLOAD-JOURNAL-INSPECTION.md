# Read-only workload journal inspection

The optional attempt writer at parent `9e86f4a0d07a6a3ba024a07939413624eff9d76e` had no inspector. The new `rehearsal.inspect_workload_journal` command checks a copied or original regular file without writing, repairing, resuming or retrying anything. It requires an expected run ID and dataset digest to detect accidental evidence mixing. Those supplied expectations and source declarations are not independent authentication.

The reader validates the schema, LF-terminated records, identity, contiguous integer sequence, UTC timestamp syntax, bounded plan and declared source-hash format. It checks unique case starts, single in-flight ordering, matching result metadata, boolean match claims, HTTP/outcome consistency and recomputed terminal totals. Unknown fields/events, duplicate/nonfinite JSON, mismatched identity/counters, orphaned results and records after a terminal are refused. Aware UTC timestamps need not be monotonic; no freshness or latency claim is inferred.

Input is bounded to a regular file, 16 MiB, 64 KiB per line/tail and 20,002 complete records; a declared plan must contain 1..10,000 cases. The file digest covers the original bytes, including any partial tail. No raw case identifiers, dataset names, exception text, journal path or arbitrary metadata are copied into the summary.

## Results and exit codes

| Result | Exit | Meaning |
| --- | --- | --- |
| `collection_finished` | 0 | Observed normal terminal, every planned start paired with a result and internally consistent counts; may contain wrong answers or all transport failures |
| `interrupted` | 1 | Consistent cancellation/interruption terminal; observed results remain separate from unpaired starts |
| `incomplete` | 1 | No complete terminal; complete prefix retained, unterminated tail ignored as a record |
| Invalid/unavailable | 2 | Sanitized refusal; no report is treated as a valid inspected collection |

**Exit 0 is not a quality pass or release gate.** Every summary has `release_authority: none`. `unknown_started` counts unpaired starts, not all possible unknown remote outcomes: a recorded transport error can also leave server execution unknown. Start markers prove local intent, not submission or receipt. The normal terminal only describes observed file structure; it cannot prove the writer returned successfully or that a final fsync succeeded. Journals are unsigned declarations and do not prove actual inference, labels, source/runtime identity, persistence durability, full frozen-case coverage or post-rollback correctness.

A partial tail after a terminal is contradictory and refused. A missing/partial header cannot satisfy identity checks and is refused. Missing result/terminal records are never manufactured. Preserve the original file and seek state/history evidence before any intervention; the inspector performs no recovery action.

## Use and reproduction

Use expected identities from the intended run's retained capture metadata, rather than silently trusting a file selected by accident:

```powershell
python -m rehearsal.inspect_workload_journal C:/approved-evidence/new-run.jsonl --expected-run-id $expectedRunId --expected-dataset-sha256 $expectedDatasetSha256
```

The illustrative path command was not executed against a live workload artifact. The local tests create owned temporary journals, inspect normal/cancelled/truncated copies and adversarial edits, and assert original bytes are unchanged. There are **twelve new methods**. Final local selection: **62 tests / 2.224 seconds / one skip** (no isolated PostgreSQL service configured), Windows Python 3.14.8. No parent replay failure count is claimed for this new interface.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_workload_journal_inspection test_workload_journal test_workload_failure_accounting test_quality_cycle_inputs test_quality_rollback_confirmation test_enterprise_staging
python -m rehearsal.documentation_links
```

[Provenance](../evidence/journal-inspection-provenance-2026-12-17.json) verifies **178 prior artifacts** and protected inputs. [Parent CI](../evidence/workload-journal-ci-49983470507.json) belongs to the preceding source. Current source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No endpoint/model/held-out request, serving process or GPU/WSL startup was used. No existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. No new model quality, load, recovery-time, GPU-memory or cost measurement was made. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and release blocked. Optional [release-phase journals](PHASE-WORKLOAD-JOURNALS.md) are now available. Abrupt-kill/power-loss durability and [staging/enterprise acceptance](ACCEPTANCE-HANDOFF.md) remain open.
