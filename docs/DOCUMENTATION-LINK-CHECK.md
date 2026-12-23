# Offline documentation link gate

A historical section rename in documentation head `4aeff49509b5baa68c9c7b4c8f3ffc3771667670` left one broken internal link even though all CI workflows passed. The link was fixed in `15167c27607df9af7c734d6de511842b59e314e6`. The old local checker lived outside the repository and used a manually maintained source list. [Previous CI aggregate](../evidence/portfolio-readme-ci-49737423463.json) retains those exact revisions and results.

The repository now owns `python -m rehearsal.documentation_links`. Engineering CI runs it before dependency installation and retains `documentation-link-evidence`, including on a non-cancelled failure. Exit 0 means supported local checks pass; exit 1 blocks the software job. No `continue-on-error`, external request, browser or model is involved.

## Scope and limits

The checker discovers README.md, SECURITY.md and all `docs/**/*.md` files. It validates local file/directory targets and Markdown fragments, including same-page fragments, generated heading suffixes, Unicode/percent-encoded links, ATX/setext headings and explicit HTML anchor id/name. Inline/image links, balanced parentheses, angle-wrapped paths, optional titles and reference definitions are supported. Explicit undefined reference links fail. Fenced examples and inline code are ignored.

Targets resolving outside the selected repository root are rejected before reading them. Reports contain source-relative paths, line numbers and reason codes rather than target contents or absolute workstation paths. HTTP(S), mail and protocol-relative external links are counted and skipped; they are never contacted. The gate does not establish external availability, full GitHub Markdown rendering, arbitrary HTML navigation or fragments in non-Markdown files. `--root` selects an explicit alternative root for offline fixtures/checkouts.

## Regression and reproduction

```bash
python -m rehearsal.documentation_links
python -m unittest discover -s tests -p test_documentation_links.py
```

Eleven synthetic tests cover the actual renamed-section failure and compatibility alias, same-page fragments, duplicate/Unicode headings, code examples, missing files/sections, balanced/reference paths, root escapes, missing front pages, CLI exit/report behavior, named anchors/setext and no-network external skipping. The first implementation missed same-page fragments: 10/11 methods passed and one errored in 0.018 seconds. After fixing it, **11/11 passed in 0.020 seconds**, Windows Python 3.14.8, no skips. This is software regression evidence, not a quality/model evaluation.

[Current repository scan](../evidence/documentation-links-scan-2026-12-16.json) records the complete source/link inventory and skipped external count. [Provenance](../evidence/documentation-links-provenance-2026-12-16.json) binds checker/tests/workflow, publication files, protected quality inputs and 152 preserved prior artifacts. Current source, tested merge, CI conclusions and skipped tests are tracked in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Lint/type tools remain unavailable locally and required in CI.

The previous source's offline workstation audit remains verified/block/pending. Model quality, frozen prompts/datasets/thresholds, the Arabic abstention regression, startup failures and network timeouts are unchanged. Independent review remains 0/30, final held-out inference and GPU startup remain paused, and [private staging/enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open. No new serving, recovery, memory or cost measurement was made; no service, credential, private setting or shared state was changed, deployed or merged.
