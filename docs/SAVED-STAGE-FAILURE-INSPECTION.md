# Saved Kubernetes failure inspection

This verification-only branch reads artifact 17632823681 from failed run 51264095554. It targets the existing draft audit branch, not main, so the existing main-targeted Kubernetes workflow is not triggered by this diagnostic PR. No original workload is retried. The verification PR should close unmerged after recording results, retaining its source branch and evidence links.

The archive is pinned to 26,105 bytes, SHA-256 cf27ed922f0a4f38fa9e88e1c659be9ee3607331535536b3da8ef77d636fdf4b, source 5c5739838e9a010374894c6ef940fca0a637115e and tested merge 616b19538ee4395b811a9cbb3b24da044e36644d. GitHub metadata and complete ZIP digest/CRCs must agree. Existing archive size/member/path/encryption bounds are retained; no extractall or raw-log publication is used.

The reader selects known release-stage wrappers and runs the original release_gate CLI in a separate checkout at the exact failed source. Report revision, protocol-fixture environment, 16-token budget and English/Arabic minima 1 remain unchanged. Derived report bytes are bound by their digest and the replayed gate must equal the saved gate exactly, after excluding the CLI's new input-report digest field. Exit 2/invalid evidence is not accepted as a valid block.

Candidate and isolated-candidate blocks are expected negative controls. Blocks at stages requiring allow are reported separately. If no such gate is identified, the reader says that saved gates did not localize the failure; it does not invent an internal failing assertion from missing later files. No model reply text, URLs, credentials, Pod identifiers or arbitrary diagnostics are exported. Generic client_timeout is not relabeled as ConnectTimeout or assigned an unrecorded duration.

Seven new synthetic tests supplement the 16 previous archive/join tests. Expected focused suite: 23 methods, no new serving tests. Actual test/audit outcomes belong in the verification PR; no local/GPU execution is claimed. Subprocess gate replay has a 15-second cooperative limit per saved report, within a six-minute job limit. The metadata read/captured subprocess output are not hard memory bounds.

Reproduction, with the exact pinned artifact/metadata and an owned source checkout:

```sh
python -m unittest discover -s tests -p 'test_retained*.py' -v
python -m rehearsal.retained_stage_failure original.zip metadata.json /absolute/path/to/source-5c57398
```

The workflow uses only contents:read/actions:read, pinned actions/source and no persisted checkout credentials. Its standard token is scoped to fixed GitHub downloads. It starts no Kubernetes cluster, inference process, restoration or deployment. Successful inspection is not a passing original workflow or release acceptance.

PR #32 remains blocked by the recorded Kubernetes failure until a justified repair and appropriate validation exist. The earlier timeout from run 50982445492 is a separate incident. Independent bilingual review/final held-out evaluation, real-model/GPU, authorized NAWA and private staging remain pending. No retry, threshold/timeout relaxation, merge or paid infrastructure.
