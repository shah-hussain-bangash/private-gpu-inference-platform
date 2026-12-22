# Preserve release-action refresh requests

## Observed race

The operations console returns early from refresh when another snapshot batch is in flight. A canary write can complete after that batch has already rendered its old overview, while its auxiliary panels are still loading. The post-action refresh is then discarded; the console can continue showing the approved-candidate summary until another poll.

PR #20 recorded that summary instead of the expected 5% canary text. The test here forces one matching schedule, rather than attributing the original failure without its request trace.

## Controlled reproduction

The browser regression uses the real temporary CPU demo and real canary endpoint. It withholds one benchmark-panel fetch after the overview has rendered, requests refresh repeatedly, applies a 5% canary, requires HTTP 200 and the action receipt, releases the held fetch and awaits the original refresh. It then requires the returned display to include the committed canary immediately. This avoids relying on a lucky polling interval. The original canary summary assertion remains, and no assertion timeout is increased.

The fetch hook and pending response belong only to the owned synthetic browser page. A finally block restores fetch and releases the held request, including on assertion failure. Credentials, requests and document payloads are not exported.

Test-first source `57330c37b0fba29e501fbdf3f1b8111fe08af1ad`, tested merge `6351831b564171dead3a3f02ade5cc211a929bba`, is based on main `a6f175441ddb88dfa6e347464268d6a886499188` and changes only the browser test. The [corrected baseline CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50990208060) passed lint/types and 125 unit tests (5.233 s, one isolated-PostgreSQL skip), then failed the intended assertion: `Post-action refresh retained stale summary: Approved candidate · candidate`. The real canary POST returned HTTP 200. This establishes a stale-view defect independently of PR #20's gateway configuration change; the exact event schedule of PR #20's earlier failure remains unproven.

The [initial fixture attempt](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50989820412), source `a1d335aa0b3ba6a35004efe2cbc94ac7fd41a400`, failed earlier on Playwright wait_for_function's unsafe-eval CSP violation. It is retained as a fixture error, not a product reproduction. The corrected test uses a DOM attribute signal; CSP remains intact.

## Candidate behavior and limits

One shared promise serializes snapshot batches. Refresh requests during a batch set one boolean pending flag and share the in-flight promise. Once the batch settles, a pending request triggers another snapshot; concurrent callers do not create a list of queued loads. Awaiting refresh waits through coalesced follow-up batches. The existing per-panel errors, eligibility checks and controls remain.

The display still depends on network/storage operations settling. This change supplies no hard fetch deadline, browser-resource bound or end-to-end serving guarantee. An operator must use server receipts, generation checks and current evidence for release decisions. Authentication, authorization, canary split/quality limits, rollback and promotion policy are unchanged.

Run in the existing [engineering workflow environment](../.github/workflows/engineering-quality.yml):

```sh
python tests/browser_smoke.py
python -m unittest discover -s tests -v
```

Local/workstation and GPU execution are unavailable. Linux CI results must identify exact source and tested merge revisions; synthetic browser checks do not accept bilingual model quality, private NAWA sources/IAM, recovery or staging. Independent label review remains 0/30 and final held-out inference paused. PR #19's separate continuous-serving timeout remains unresolved.
