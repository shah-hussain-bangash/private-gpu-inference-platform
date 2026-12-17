# Restore manifest record validation

The restore verifier previously accepted some malformed declarations before comparing source/restored content. A dictionary keyed by a 64-character digest could impersonate a table row array and produce the same normalized digest. Boolean/floating metadata, incomplete or malformed release revision fields, ignored extra fields and duplicate JSON keys could also be accepted. Other malformed shapes raised inconsistent runtime exceptions. These are reproduced parser weaknesses with authored input, not demonstrated compromise or a production database restore bypass.

`parse_manifest` now requires strict finite JSON with unique keys, known record kinds and exact field sets. Catalog metadata uses actual integers (excluding booleans/floats); release state requires a nonnegative integer generation, a nonempty active revision string and a null or nonempty previous revision string. Table rows must be arrays of digest strings; sequence state must be a two-item array with an integer and a boolean. Relation names are nonempty strings and cannot appear under both table and sequence kinds. Direct parser row limits match the existing bounded SQL plan. Existing row/relation limits, required application tables and singleton release state remain enforced.

Valid duplicate row hashes remain a multiset, so repeated identical rows preserve their count. Negative sequence values and false `is_called` remain valid. Valid normalized content/hash representations are unchanged; no existing archive or historic evidence is rewritten. Format validation does not prove database DDL equality, trusted artifact identity, a consistent transaction spanning separately captured checkpoints, or off-host/full-service recovery.

Malformed source manifests stop verification before dump/restore commands. A malformed restored manifest stops content verification and archive publication after the mocked restore stage. Public failure reports use fixed codes and omit raw input/command diagnostics. Existing destination, separate/empty target and archive-publication controls are unchanged. No real database, shared state or existing archive was accessed by the new local tests.

## Verification and reproduction

Twelve new methods against exact parent `194d4d6e260c0fe41162b35814ea801ccb53c182`: **12 tests / 0.012 seconds**, eleven nonpassing methods, **20 assertion failures and four errors across subcases**, Windows Python 3.14.8. Some old errors are wrong exception classifications; not every nonpassing case represents accepted evidence. Old mocked pipeline outcomes also depend on the existing POSIX directory-fsync requirement; these are not real restore results. The valid duplicate-hash/negative-sequence control passed on the parent.

Candidate local selection: **25 tests / 0.413 seconds / one skip**: the archive-durability test requires POSIX directory fsync and was skipped on Windows. Tests cover malformed containers/types, ambiguous JSON, revision shape, duplicate relation kinds and source/restored failure placement. PostgreSQL operations are mocked; the only dump bytes are authored temporary fixture data. No parent failures were retried merely to seek green.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_restore_manifest_schema test_shared_recovery test_production_readiness
python -m rehearsal.documentation_links
```

The existing PostgreSQL CI workflow separately executes its isolated restore/corruption fixture in disposable databases. Its source-bound results remain separate from local mocks and from live private-staging/off-host acceptance. Do not run restore commands against shared or existing targets without the required authorization/configuration.

[Provenance](../evidence/restore-manifest-provenance-2026-12-17.json) verifies **182 prior artifacts** and protected inputs. [Parent CI](../evidence/phase-journal-ci-49987741257.json) belongs to the preceding source. Current source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No new model quality, serving load, recovery-time, GPU-memory or cost measurement was made. No inference/GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and overall release blocked. Historical failures and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
