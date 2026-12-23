# Reproduce the retained workstation decision without a GPU

Run from this repository with its locked Python dependencies installed:

```bash
python -m rehearsal.workstation_audit
```

The [audit command](../rehearsal/workstation_audit.py) reads the retained December 11 evidence and prints a compact JSON ledger. It performs no model requests, cloud operations, label approval, promotion or state writes. Local execution returned **1**, with `audit_status: verified`, `release_decision: block` and `heldout_review: pending`.

| Exit | Meaning |
| --- | --- |
| 1 | The curated bundle is internally consistent; its release remains blocked |
| 2 | Verification failed; output is an invalid/blocked summary with no raw exception payload |
| 0 | Reserved by the argument parser for help; never a release allowance from this command |

The [CPU workflow](../.github/workflows/cpu-rehearsal.yml) requires exit 1 and the verified/blocked/pending fields, then retains `workstation-evidence-audit.json` as the `workstation-evidence-audit` artifact. A green workflow means these expected checks passed; it does not turn the blocked result into approval. PR #19 records commit-specific CI runs and test checkouts.

## What it verifies

- Exact hashes and valid, unambiguous finite JSON for seven recorded GPU data files and four frozen inputs, including the still-pending review manifest.
- LF-normalized hashes for the four source/test files identified by the latest versioned replay. The six historical measurement-source hashes remain archived metadata; they are not compared with today's changed checkout or authenticated by this audit.
- The raw report's measured revision and digest, original decision digest, manifest inventories and replay reference identities.
- Current offline decision equality with the [versioned replay](../evidence/execution-envelope-replay-2026-12-11.json), its one recorded execution-gate delta and unchanged non-gate fields.
- Paired exposed-error analysis equality with the retained diagnostic. No new answers or quality samples are collected.

Current output has three passing gates: challenge, recorded source integrity and inference settings. Held-out, review capture, baseline-prompt capture, generation observations, final artifact/runtime evidence and final execution-envelope checks remain failed or pending. The [completion-gate explanation](FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency) distinguishes absent final metadata from failed historical inference. The audit's recorded source-integrity flag is not an independent reconstruction of the old process or checkout.

## Tests and failure handling

```bash
python -m unittest discover -s tests -p test_workstation_audit.py -v
python -m unittest discover -s tests -v
```

Six [regression tests](../tests/test_workstation_audit.py) use temporary copies and injected corruption: changed bytes, source drift, omitted/foreign manifest entries, decision/delta drift, duplicate keys, nonfinite JSON and redacted CLI failures. A request-function spy remains unused. These are software fixtures, not independent acceptance or real-model failure-recovery measurements.

The reader deliberately supports this curated snapshot, not arbitrary uploaded reports. Fixed manifest inventories prevent omitted files or external paths from being silently accepted. It rejects mismatches rather than rewriting reports or filling missing telemetry. It does not verify independently signed provenance, protect against an actor who rewrites both data and manifests, or provide general source/model authentication.

## When inputs legitimately change

The pending review bytes and current replay-source hashes are pinned. A later approved review, compiler revision or dataset cycle may make this snapshot audit fail. **Do not revert an approved review or loosen criteria to obtain a green audit.** Preserve the old bundle, record a new versioned decision and manifest, update the curated audit deliberately, and retain the old/new delta. Use a disposable historical checkout to reproduce an older compiler when needed.

Independent label review/final held-out inference remain pending at the owner's request. The [staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance), intended-deployment enforcement, real-model canary/rollback, full-service recovery and enterprise acceptance remain open. No cost advantage or production-readiness claim follows from verified checksums.
