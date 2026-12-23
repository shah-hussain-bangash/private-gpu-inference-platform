# Managed release evidence binding — 14 December 2026

A subsequent [optional local evidence journal](LOCAL-EVIDENCE-FENCE.md) preserves a committed hold across fresh gateway processes when primary revocation fails. The unconfigured mode described below remains memory-only after failed persistence. Simultaneous journal/primary failure still loses the hold across reconstruction; shared/distributed recovery remains open.

A separate [frozen workstation admission mode](FROZEN-RELEASE-ADMISSION.md) now connects the existing final checker to candidate admission with no inference or legacy fallback. This page describes the legacy mode. Real review/final evidence still remain pending; the new mode has only negative real-state and positive protocol-fixture evidence.

The managed gateway now binds its **legacy dataset evaluation** to the actual prompt, model alias, verifier sources and retained report. It checks those inputs again before candidate use and persists observed invalidation. Previously the dataset digest was captured at startup and checked during validation; an artifact changed after approval was not rechecked before promotion/canary routing.

**This is not the frozen workstation final gate.** Managed validation still uses its existing configured legacy dataset (`bilingual-v1` or exposed `bilingual-holdout-v1`) and `baseline` prompt. It does not evaluate frozen `bilingual-fewshot-v1`, import independent label approval or accept the new task/document workflow. The final held-out run remains pending. Overall production release remains blocked, regardless of a synthetic legacy approval.

## What changed

- Initialization captures a deep copy of configuration and a binding for the exact dataset bytes, live `baseline` prompt rules, explicit validation model alias `local-test`, and LF-normalized hashes of ten evaluator/gateway/backend/release source files. This binding joins the existing release-policy fingerprint, declared model/runtime catalog fingerprint, thresholds and output/context/canary settings. Existing approvals from an older binding require fresh validation; no schema migration is needed.
- Validation checks before inference and after evaluation. It retains the non-traced report (case IDs/outcomes, correctness flags, counts and metadata), report digest, input binding and revision fingerprint in the same validation detail/approval audit record. Prompt/source text, answer keys, generated answer text, credentials and private paths are not added. The actual declared prompt/model alias must match; no alternate prompt is substituted.
- Before promotion/canary start, and again after readiness awaits, the gateway rechecks inputs, report digest/identity and the report against existing count/category thresholds. Candidate routing also checks evidence; the background canary guard checks without requiring application traffic. Approval age, generation fencing, distinct promoter and staged canary requirements still apply. No threshold was lowered.
- Observed stale/missing/inconsistent evidence clears approval and canary in one generation-checked transaction with an `evidence_invalidated` event. Active/previous revisions remain unchanged. Restoring bytes after a persisted invalidation does not revive approval. Fresh validation is required.
- If the invalidation audit write fails, routing stays on the active revision and the old database state remains unconfirmed. A process-local generation hold prevents restoring bytes from reviving that same observed generation in that process. Successful revocation persists across reopen. **The local hold is not durable across restart or shared with another replica after failed persistence**: reconcile the database/audit failure before restarting or allowing another replica to reuse that state.
- Rollback retains its existing target, readiness and generation checks and remains available with stale evaluation inputs. The guard does not automatically roll back an already promoted active revision or establish that running model weights/runtime match declared catalog digests.

Checks are cooperative reads, not an atomic lease over filesystem changes and the database commit. Operator-controlled artifacts must be immutable for the approval window. Edits restored before any check, privileged runtime/database tampering, host failure and independent authenticity are not proven. Source hashes are consistency metadata, not signed runtime attestation. The retained legacy report can replay counts/thresholds; it cannot independently re-score answer truth because answer text is not retained by this legacy gate. Full frozen evaluation/review/runtime provenance and intended-deployment release acceptance remain open.

## Local checks and observed failures

Final guard suite: **16/16 in 45.682 s**, no skips. It covers valid reopen/promotion; dataset/source/prompt/model/report drift; missing artifacts; malformed/recomputed failing report; drift during validation/readiness; canary routing/background invalidation; audit-fault rollback and local hold; generation fencing; strict Boolean approval; captured configuration; and rollback with stale inputs. Existing release-store checks **10/10 in 0.020 s** passed. Earlier compatibility checks passed for canary **4/4**, failed validation **1/1** and cancellation **4/4**; current full CI is recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Required lint/mypy passed.

Two unsuccessful development checks are retained:

1. The initial 16-case run had three setup errors in 34.709 s because the test requested one canary sample, below the existing minimum of five. The fixture was corrected to five; production minima were unchanged.
2. An extended one-case audit-failure test failed in 2.717 s: restoring artifact bytes after failed audit persistence resumed the synthetic candidate. The process-local hold fixed that observed case. It does not turn failed persistence into cross-restart/replica durability.

Local PostgreSQL checks ran two tests: the target guard passed and native integration skipped because the dedicated fixture was unavailable. CI now creates **only a new database inside its existing disposable PostgreSQL container**, with verified loopback TLS, explicit opt-in and an empty-target check. Its separate native command tests stale generation, audit insertion fault/SQLSTATE, unchanged approval/canary/state/history across new connections, retry with one revocation event and stale retry refusal. This is transaction evidence, not model release, staging, failover, restore or service recovery. Results/skips and tested commit are recorded in PR #19; the existing rollback fixture remains separate.

## Synthetic API circuit

The [observed native-process/ASGI trace](../evidence/release-evidence-native-2026-12-14.json) used only copied legacy data, a label-copying synthetic backend and a new private database:

| Step | HTTP | Generation / active |
| --- | --- | --- |
| Validate synthetic candidate | 200 | 1 / stable |
| Change copied dataset bytes; attempt promotion | 409 | 2 / stable, approval revoked |
| Restore bytes; attempt old approval again | 409 | 2 / stable |
| Fresh validation | 200 | 3 / stable |
| Promote with fresh approval | 200 | 4 / candidate |
| Change copied inputs; rollback | 200 | 5 / stable |

Fresh connections confirmed generation five, stable active state, five ordered audit events and SQLite integrity `ok`. These are synthetic release-control results, not a new baseline/candidate quality comparison or a recovery-time measurement. The trace's declared configuration revision is explicitly synthetic. Local execution used dirty source bytes; the [provenance ledger](../evidence/release-evidence-provenance-2026-12-14.json) binds executed source and publication hashes without claiming a clean measured checkout. Native stdout was emitted successfully; a later logging-wrapper error required copying/cross-checking the trace against the saved private database. The demonstration was not rerun.

## Reproduce and acceptance dependencies

```bash
python -m unittest discover -s tests -p test_release_evidence.py -v
python -m unittest discover -s tests -p test_managed_release.py -v
python -m unittest discover -s tests -p test_postgres_release_evidence.py -v
python -m rehearsal.release_evidence_demo
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

The demo opens no listening port, starts no model and defaults to its own temporary namespace. Retention requires a new `--private-directory` outside the checkout; existing namespaces are refused. Do not modify real evaluation files, existing catalogs, credentials or databases to reproduce it. PostgreSQL native checks require the dedicated disposable CI database/guard flags; never point them at shared state.

Before actual frozen-policy release, bind independently reviewed final evidence to the exact approved model, frozen prompt, datasets, settings, hardware/runtime and serving revision; verify real worker identity and policy enforcement in the intended environment. Independent review/final-run resumption, authorized containment/startup, real-model canary/rollback, source/IAM/human workflow and private staging are still pending. No new real-model quality, throughput, latency, GPU-memory, recovery or matched cost measurement is claimed.
