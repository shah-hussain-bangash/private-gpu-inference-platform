# Synthetic bilingual development stress pack

This [18-pair development pack](../evaluation/development/bilingual-stress-v1.json) targets weaknesses observed in the exposed experiments: confirmed-versus-accepted field selection, full identifiers, quoted task cues, unresolved conflict, answerable abstention and positional citation credit. It contains **36 cases**, is assistant-authored and synthetic, and has **no owner or independent label review recorded**. It is not the pending fresh held-out corpus, a new release gate or a model-quality result.

## Authored coverage

| Group | Cases per language | Intended coverage |
| --- | ---: | --- |
| Extraction | 6 | Confirmed/accepted/received fields, complete identifier, quoted UNKNOWN/source cue and Arabic decimal digits |
| Citation | 6 | Three source labels per case; annotated target first/middle/last twice each |
| Required abstention | 3 | Equal-authority unresolved conflict, missing requested record field and an unapproved proposed date |
| Answerable abstention controls | 3 | Actual agreement despite conditional wording, explicit supersession and irrelevant conflict on another record |

The English and Arabic cases share annotated categories/answers and pair IDs. **This is structural alignment, not independently verified translation equivalence or label correctness.** Author rationales in `pair_notes` are outside model prompt strings. They explain intended answers for later review; they are not independent adjudication. Citation-position checks locate the annotated label among brackets; they do not decide which record semantically supports a claim.

The [coverage report](../evidence/development-stress-coverage-2026-12-12.json) verifies those counts and applies five existing prompt-only rules. These are **180 deterministic predictions**, not 180 inference requests or independent examples. Per language, always `UNKNOWN` matches 3/3 required abstentions and 0/3 answerable controls; first-source and last-source rules each match 2/6 citation labels. Poor shortcut scores do not prove difficulty, generalisation or freedom from other cues.

## Reproduce without a model

```bash
python -m rehearsal.development_coverage
python -m unittest discover -s tests -p test_development_coverage.py -v
ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
```

The CLI has no input/dataset selector. It reads the fixed development filename, checks its byte capture, declared development/synthetic/unreviewed status, unique pair notes, cohort counts and citation positions, then scores raw-prompt shortcuts. Exit 0 means structural diagnostic completion, never semantic approval or candidate eligibility. Invalid input exits 2 with fixed stderr and no report JSON. It creates no client, invokes no model and changes no release state.

Six local controls pass in 0.077 s; existing project lint passed. They test balanced structure, shortcut controls, exclusion from existing execution selectors, note/prompt separation, malformed identity/provenance/target/capture refusal and fixed reads/no clients/error privacy. The full local suite was not rerun for this isolated new data/offline module; publication CI/full-suite skips and tested merge revision are recorded in draft PR #19. [Exact dataset/source/test hashes and verification](../evidence/development-stress-provenance-2026-12-12.json).

The dataset's authored Windows CRLF bytes are preserved with `-text`; a default Git whitespace check initially flagged those CR bytes. The CRLF-aware committed-byte check passes, and the inspected dataset equals its Git blob. Its SHA-256 identifies the exact review version rather than a normalised copy.

## Review and later development

[Open the checksum-bound development label packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md). It shows all 18 English/Arabic pairs, blank reviewer fields and collapsed author keys. The key is already public; collapsing it is a reading convenience, not enforced blinding. Record answers, equivalence/support concerns, proposed corrections, reviewer identity/date/reference and the exact dataset SHA in a separate review record. Generation does not mark any label reviewed.

```bash
python -m rehearsal.development_review --check
python -m rehearsal.development_review
python -m unittest discover -s tests -p test_development_review.py -v
```

Default output is Markdown on stdout; use a fresh review copy when saving feedback. `--check` compares the checked-in generated text: exit 0 means current unreviewed text, exit 1 means text differs, and exit 2 means inputs/artifact cannot be verified. A text difference is not a judgment of reviewer feedback or label correctness. The command neither edits the dataset nor records approval. [Generator/data hashes and checks](../evidence/development-review-provenance-2026-12-12.json) retain the original data version and pending review state.


Review every pair for English–Arabic equivalence, factual support, requested field, ambiguity, expected output and rationale. Fix incorrect labels/prompts before model use. Structural counts describe v1 author intent: legitimate corrections need a reviewed version and corresponding coverage updates, **never relabelling to make the counts pass**.

The pack is not registered in the current serving/final/development-runner selectors. Later use needs a separate reviewed development plan, viable supervised existing hardware and recorded baseline/candidate/settings/source. A two-variant comparison would plan 36 requests per variant / 72 scored requests; **none ran here**. Those would still be exposed development examples. Current evaluation supplies task metadata, so natural-request routing requires its own contract/evaluation.

This published pack must never be presented as fresh acceptance data or silently replace the frozen v1 candidate/held-out cycle. The original independent review/final inference remain pending; all four frozen inputs and 69 previous evidence artifacts are unchanged. Historical per-language, joint-pair and repeat-comparison reports replay exactly, with the existing block retained. No serving/recovery/cost measurement or threshold change occurred. [Acceptance handoff](ACCEPTANCE-HANDOFF.md) · [Frozen policy](../evaluation/workstation-quality-policy-v1.json).
