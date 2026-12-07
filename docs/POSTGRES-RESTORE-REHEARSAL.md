# PostgreSQL restore integrity rehearsal

The restore verifier now checks content and sequence state, not just row counts and a release generation. It publishes an archive only after the restored public-table content matches the observed source checkpoints. A same-count wrong-value restore must fail.

This is database restoration evidence. It does not demonstrate gateway failover, inference recovery, off-host retention, point-in-time recovery or full service recovery. Private staging and enterprise acceptance remain pending. The frozen bilingual candidate, datasets, review status and thresholds are unchanged.

## What is checked

`rehearsal.shared_recovery` uses named libpq services and `sslmode=verify-full`. It refuses the same database identity, a target containing user objects, an existing archive path and unsupported database scopes. Restoration uses a single transaction into the dedicated empty target; it does not use `--clean` or restore over live state.

Read-only repeatable-read manifests cover all ordinary/partitioned public tables, including additional application tables beyond the old fixed six-table count check. They hash complete row representations, retain duplicate rows and compare sequence counters/called state. Per-row hashes remain internal; reports contain aggregate table/sequence digests, counts and release revision metadata. The PostgreSQL implementation uses [native SHA-256 functions](https://www.postgresql.org/docs/16/functions-binarystring.html) and [psql generated-query execution with stop-on-error](https://www.postgresql.org/docs/16/app-psql.html).

Source manifests are captured before the dump and after restore verification. A mismatch refuses publication. This requires an operator-approved quiescent write window: matching checkpoints do not prove that no transient writes occurred between them, and are not an RPO-zero or point-in-time claim. The dump has its own PostgreSQL snapshot; the manifests are separate read snapshots. Complete DDL, roles and grants are outside the logical-content comparison. Foreign/materialized relations and non-public user data relations are refused rather than silently omitted.

The default/hard maximum is 10,000 rows per table and 64 table/sequence relations. The reader requests one extra row and rejects overflow, so a truncated comparison cannot pass. A lower `--max-rows` can bound a rehearsal further. Larger estates need an approved streaming/backup verification procedure; do not infer coverage for them.

Reports distinguish client-confirmed restore duration, content-verification duration and total elapsed time. Failure JSON records the failed phase and completed checkpoints while omitting raw database diagnostics and credentials. A failed restore is not proof that the isolated target remains empty. An archive link can exist if its final directory durability sync fails; that is reported separately from successful publication. POSIX hard links and directory fsync are required. Local archive publication does not establish off-host, immutable or encrypted retention.

## Disposable CI exercise

The existing enterprise rehearsal creates two additional databases inside its disposable PostgreSQL container. It uses matching PostgreSQL 16 client containers, verified TLS and a restricted fixture service file. No existing private database, credentials or running workstation service is changed.

The fixture uses the real application schema and release APIs with deterministic model backends. It validates/promotes a synthetic candidate, includes English and Arabic stored probe rows, dumps/restores into the empty target and checks:

- Exact table-content and sequence-state manifests, including release/audit/operations state.
- Same-database and nonempty-target refusal before restoration starts, with unchanged target content after the refusals.
- A new gateway reading the restored candidate/stable rollback revision and generation, plus two exact synthetic English/Arabic requests.
- Equal-row-count corruption detection after deliberately changing a probe value.
- Sequence-only corruption detection with unchanged table rows.

The target is deliberately altered only after successful restore and smoke verification to exercise negative controls. It is disposable. This does not model a production outage, traffic failover or GPU inference. Only aggregate JSON evidence is uploaded; dumps, service files, passwords and database payloads stay in the ephemeral job directory.

Results are pending execution when this implementation is committed. Current checks and artifacts are tracked in [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Failed attempts remain visible; measured results must identify the exact tested revision.

## Reproduce

Use the existing enterprise CI job for the disposable fixture, or an explicitly prepared dedicated local PostgreSQL fixture with the same guarded database/service names. `rehearsal.postgres_restore_fixture` requires the explicit disposable-fixture flag and loopback fixture DSNs; it is not a production backup command.

For an approved operator restore, configure the restricted libpq service file and an empty separate target, retain stable model/configuration artifacts, stop writers for the agreed window and use matching client/server majors:

```bash
python -m rehearsal.shared_recovery \
  --source-service APPROVED_SOURCE --restore-service EMPTY_DISPOSABLE_TARGET \
  --destination /approved-private-directory/new-snapshot.dump --max-rows 1000 \
  > /approved-private-directory/restore-report.json
```

Exit 0 means the declared content checks and archive publication completed. Exit 2 means failure/refusal; inspect its structured phase report. Do not repoint this command at a shared live target. Checkpoints and safety guards do not replace authorization or independent acceptance.
