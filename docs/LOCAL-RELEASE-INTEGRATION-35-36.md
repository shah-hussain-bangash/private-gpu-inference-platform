# Pinned local release integration verification

This verification branch combines PR35 (`f13df1b8d93c57a71233b85dfcacc1e5ea39eb1f`) and PR36 (`e8ba058e0c61d49e5fc6d7626d576c3d929f719b`) against main `a6f175441ddb88dfa6e347464268d6a886499188`. It does not merge either PR or change its head. The source inputs and blob IDs are recorded in [the ledger](../evidence/local-release-35-36-integration-inputs.json).

## Composition and interaction checks

The combined gateway uses PR36's validation ownership and pending state plus PR35's complete bounded probe. Those changes are in separate parts of the same file. Both original test files and scope guides are copied unchanged. Shared documents retain PR35's text and append PR36's additions. No other runtime file changes.

Three integration methods start with an earlier successful approval, then make a revalidation emit a valid prefix before an Arabic late failure, an English cancellation or an Arabic timeout. The checks require approval to stay pending while the tail is unresolved; promotion and overlapping validation stay blocked, ordinary stable inference can use remaining capacity, sources close, capacity returns, and a subsequent full validation can promote and roll back. These methods exercise the intersection that neither focused PR tests alone. Timing is event-coordinated; timeout watchdogs prevent indefinite tests, not performance claims.

```sh
python -m unittest discover -s tests -p test_combined_release.py -v
python -m unittest discover -s tests -v
```

Expected full discovery:142 methods =125 base +8 PR35 +6 PR36 +3 interactions. Counts in the two copied individual guides describe their respective focused branches, not this combined branch. CI results, tested merge revision, skips and fixture measurements are recorded in the verification PR. Source manifests intentionally record CI pending at commit creation; they do not attest later results.

## Evidence boundaries

This is an isolated verification branch intended to remain unmerged after its run. No production release, external deployment or workstation execution is authorized. Existing GitHub CI creates its owned short-lived fixture environment. Workflows, evaluation and existing evidence are preserved; frozen English/Arabic quality criteria are unchanged.

A passing fixture check is not real-model language quality, independent labels, GPU memory/latency or enterprise acceptance. Cancelled validation leaves generation unchanged and approval pending, as documented in PR36; cleanup remains cooperative and process-local. Managed/durable controllers and historical timeout defects are outside this verification. Independent label review/final held-out run, workstation/GPU, authorized NAWA and private staging/full-service recovery remain open.
