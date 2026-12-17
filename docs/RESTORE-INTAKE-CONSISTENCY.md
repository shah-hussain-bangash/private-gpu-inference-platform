# Dashboard restore evidence intake consistency

The restore checklist importer previously used a singleton restored release-state row plus duration/loss claims to mark checks passed. It ignored the verifier status, checkpoint flags and content manifests. An authored report declaring failure or an unverified archive could therefore show passed restore checks. This affected advisory checklist evidence; no actual restore, model promotion or overall production acceptance bypass is demonstrated.

New restore imports require the current verifier schema (2), supported scope, explicit revision/deployment binding and an operator-approved-staging environment claim. The producer/importer share the seven checkpoint names. Reports declaring failure, or containing any explicit failed checkpoint, record both restore/recovery checks as failed. Such partial failures need no invented archive, restored counts or loss numbers. Malformed checkpoint types, legacy count-only reports and missing target binding are refused.

A claimed successful report must identify a nonempty archive and bounded table/sequence manifest metadata, preserve typed release revision/generation fields and include the producer's restored summary. The importer recomputes the declared content-manifest digest and requires it to match both source/restored fingerprints; required table counts and generation must agree with the summary. Row/relation limits and singleton release state remain enforced. Format errors are refused; valid-shaped contradictory hashes/counts record failures. Archive bytes are not fetched or independently hashed by intake.

The restore-command duration and operator-reported commit-loss counts retain the existing target comparisons. Their wording now distinguishes reported loss from measured restore-command time. Matching source checkpoints do not establish zero lost commits, off-host retention, a service RTO or full recovery. Environment/identity declarations and digests are not independent authentication. A consistent fabricated report is still a declaration, not trusted private-staging acceptance.

## Operator compatibility

Use actual schema-2 output from the approved verifier and retain its status/checkpoint/content fields. Attach the correct tested `git_revision`, intended `deployment` and `environment: operator-approved-staging` declarations, and the existing recovery target/loss fields only when independently supportable. The verifier itself does not emit or establish those deployment/data-loss claims. Never relabel CI fixtures as staging, manufacture missing historical fields or infer zero loss from checkpoint equality. Known fixture labels are still refused.

This change validates newly imported evidence; it does not rewrite historical artifacts, migrate existing reviews, change an active release or independently approve any deployment. Invalid uploads return the existing 422 response; valid failure reports can be stored as failed checklist evidence. Existing authorization and review-version checks remain intact.

## Verification and reproduction

Thirteen new methods against exact parent `a34c785b070131d224a1a46248f2556d97bd8cf3`: **13 tests / 0.194 seconds**, ten nonpassing methods, **26 assertion failures and one error across subcases**, Windows Python 3.14.8. The tests reproduce ignored failure flags/content differences and legacy acceptance; the partial old report raised a missing-field error. All report content, environment claims and hashes in these tests are authored fixtures, not real restore evidence.

Candidate local selection: **38 tests / 0.606 seconds / one skip**: POSIX directory-fsync archive durability is not tested on Windows. Tests cover each failed checkpoint, partial failure, schema/target binding, manifest/hash/count contradictions and unchanged time/loss bounds. The authenticated ASGI endpoint test stores failed checks in an owned temporary SQLite database and confirms active revision/generation remain unchanged. No real PostgreSQL command, existing database, endpoint/model/held-out request or private staging was used locally.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_restore_report_intake test_production_readiness test_shared_recovery test_restore_manifest_schema
python -m rehearsal.documentation_links
```

[Provenance](../evidence/restore-intake-provenance-2026-12-17.json) verifies **186 prior artifacts** and protected inputs. [Parent CI](../evidence/release-receipt-ci-49994764911.json) belongs to the preceding source. Current source/merge, CI conclusions and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). The separate disposable PostgreSQL CI fixture remains software/database-test evidence, not live private-staging acceptance.

No real-model/live-staging quality, serving, release or recovery measurements were made. No GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and release blocked. Historical failures and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
