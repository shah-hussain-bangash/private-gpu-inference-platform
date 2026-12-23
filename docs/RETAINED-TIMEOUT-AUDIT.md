# Offline audit of the retained timeout

The original CPU run 50982445492 failed its promotion-traffic gate. During workstation unavailability, the GitHub connector exposes artifact metadata/download references but has not provided ZIP-content inspection. This focused audit reads artifact 17514344315 in an existing GitHub Actions runner and replays the saved gate inputs against source ed0ad088cb7b88286423ed3b793f05bef8b12ea0. It does not retry that failed serving workload.

## Fixed inputs and controls

The CLI has no artifact/source/digest override. It requires the original artifact ID, run ID, source revision, 842,031-byte size and SHA-256 e6524371e93442a7de0cf5c4a6844d7861ef11001868c1e1eeed2fbb1df1c363. Metadata must agree and remain unexpired. ZIP CRCs are checked before selecting the unique caller observations and progress checkpoint.

Inventory limits are 8 MiB compressed, 512 members, 64 MiB declared total uncompressed and 8 MiB per member. Duplicate/ambiguous names, absolute/backslash/traversal names and encryption are refused. No extractall is used. Only two known input paths are written to a new temporary selection directory, with existing destinations refused. These are cooperative input/inventory limits, not a hard parser CPU/memory/filesystem guarantee. Metadata reads remain separately unbounded by the module.

The workflow has contents:read/actions:read only, no write/OIDC permissions. Its standard token is scoped to the fixed GitHub API download step. Both checkouts disable persisted credentials; actions and the original incident source are pinned. Fork PRs skip the archive job rather than receive broader permissions. The job has a six-minute outer limit and does not start inference, a cluster, restore a database, change credentials or deploy. Ordinary repository workflows separately retain their existing disposable fixture checks.

## Original gate must still block

The selected files are passed to the exact original promotion_traffic_gate module. The replay step requires exit 1. Exit 0 (allow), exit 2 (invalid inputs) or another failure makes the audit fail. A successful audit means valid inspection of the original blocking decision, never successful original serving.

The report checks the gate's saved-input digests, recomputed summary, language tallies, request count and check inventory against the selected caller evidence. It exports only the one failed probe's validated language/case mapping, worker, hexadecimal probe ID, bounded numeric timings and allowlisted caller events/exception types. No raw logs, prompt/answer text, URLs, tokens or arbitrary diagnostic fields are copied. The source gate's aggregate JSON and sanitized summary are retained for 90 days; the original ZIP and selected raw inputs are not uploaded.

These are consistency/provenance checks under trusted pinned source and GitHub metadata, not independent cryptographic attestation of an execution. A provided gate-result JSON is not proof by itself that an authorized runner executed the gate.

## Reproduction and tests

With the pinned incident artifact and metadata available in an owned temporary directory:

```sh
python -m unittest discover -s tests -p test_retained_timeout.py -v
python -m rehearsal.retained_timeout prepare original.zip metadata.json new-selection
# In a separate checkout at ed0ad088cb7b88286423ed3b793f05bef8b12ea0:
python -m rehearsal.promotion_traffic_gate /absolute/path/to/new-selection > gate.json
# Require that command's exit to be exactly 1, then from the audit checkout:
python -m rehearsal.retained_timeout report original.zip metadata.json gate.json
```

Nine methods use owned in-memory synthetic ZIPs and mock gate outputs, including digest/metadata mismatch, inventory/path/CRC controls, safe field export, gate contradictions, no-overwrite CLI behavior and strict JSON. Tests pass explicit synthetic pins to the Python function; the CLI always uses the fixed real-incident PIN. With the seven server-correlation methods, the expected full suite is 141 methods (125 main + nine archive controls + seven joins). Actual counts, skips and the real archive audit result must come from source-bound CI. No workstation/local test or GPU execution is claimed.

## Remaining scope

Caller transport events may identify which stage timed out. They do not establish server receipt, packet loss, routing/network-policy cause or a causal repair. The audit does not scan raw server logs. Missing records from bounded logs would not by themselves prove where a request was lost.

The original gate remains blocked regardless of a successful offline audit. Independent bilingual review/final held-out inference, real-model/GPU, authorized NAWA sources/IAM, private staging and full-service recovery acceptance remain pending. No prompt, dataset, scoring rule, frozen quality threshold, serving timeout, release assertion or existing workflow is changed. Archive expiry (29 December 2026) can legitimately block a future run; no replacement input or renewed inference should be substituted to obtain green.

## Bounded server correlation follow-up

The report now scans only direct filtered trace JSON members under the same promotion-correlation root as the selected checkpoint. Up to 32 trace files and 10,000 retained rows per file are accepted. Every retained row is revalidated before publishing a join result; malformed/ambiguous documents fail inspection rather than becoming a false zero-match result. Up to 192 matching server records can be exported. The original nine tests remain unchanged; seven tests in test_retained_correlation.py cover positive joins, bounded absence/positive controls, root scope, capture flags, malformed rows, limits and caller/server separation.

Only validated gateway, upstream and gateway_httpx records can count as server matches. A caller record cannot establish server receipt. The result includes digests/counts for inspected trace files without exposing Pod filenames, counts of other caller IDs observed in server records, and the failed probe's allowlisted matching rows. Unknown fields and marker contents are not exported. File-local trace elapsed times are retained; no cross-process clock ordering or full window coverage is claimed.

Capture error/pending markers, reported rejected/overflow rows and trace-limit records remain explicit. No retained trace files is a separate unavailable state; zero matches in retained files is not proof of non-receipt, packet loss or a causal explanation. Original source gate replay still must block/exit 1. No source capture scope, retry, timeout, quality threshold, serving setting or workflow permission changes.
