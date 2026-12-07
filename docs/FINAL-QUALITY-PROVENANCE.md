# Comparable final quality evidence

Final held-out inference remains pending independent label review. This change adds reproducibility controls and tests; it does not run that evaluation, approve labels or change frozen criteria.

## Before model startup

The final runner still requires approval of the exact 30-pair corpus and a clean checkout first. It then compares cached model/config/tokenizer file names, sizes and SHA-256 hashes against the [archived workstation baseline](../evidence/quality-serving-recovery.json). A changed, missing or additional relevant file blocks startup. No downloads occur. The baseline artifact's raw digest is recorded, and byte-preserving Git attributes keep that reference stable across platforms.

The selected vLLM environment's adjacent Python interpreter supplies Python, vLLM, torch and transformers versions using bounded metadata commands. A bounded NVIDIA inventory query records device names, driver and total MiB. The vLLM version and inventory must match the archived baseline before startup. A mismatch needs a separately documented comparison cycle; do not relabel another model or loosen the frozen quality policy to pass this run.

## After the run and during offline replay

Files are hashed again and runtime/hardware metadata is captured again. The decision requires these explicit gates, regardless of the suite's declared phase:

| Gate | Required evidence |
| --- | --- |
| `baseline_artifacts` | Exact original reference digest and matching before/after model/config/tokenizer manifests |
| `inference_settings` | Frozen settings plus seed 0, vLLM generation configuration and float16 execution; types checked |
| `baseline_runtime_hardware` | Captured vLLM version and device/driver/total-memory inventory match the archived baseline |
| `runtime_hardware_stability` | Nonempty Python/package/GPU metadata unchanged across the run |
| `execution_completed` | The full runner completed successfully |

Missing or failed evidence blocks local quality acceptance. Failed startup is retained with no measured runs. Existing per-language quality, citation, abstention, completion, regression, prompt/dataset/revision, source-integrity and independent-review checks remain required. Post-run metadata-capture failures are retained by error type and leave gates failed. Metadata commands have 15-second timeouts. No raw environment variables, paths to credentials or device UUIDs are published.

Historical reports are not rewritten to add observations they never captured. Archived GPU replay still passes the exposed challenge (baseline EN 8/9, AR 5/9; candidate 9/9 each) and blocks overall release: independent held-out review is pending, and the old report lacks the newly required before/after provenance. These additional checks cannot retroactively turn old measurements into final acceptance.

## Reproduce software checks

```bash
python -m unittest discover -s tests -p 'test_workstation*.py' -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1: archived replay is blocked; no model inference occurs.
```

Tests use synthetic files and mocked metadata/processes. They check altered/missing tokenizers, reference/output drift, settings types, runtime changes, metadata command bounds, phase-label bypass and a failed artifact preflight that never starts the model. The pending-review startup test still runs. The initial new startup test failed because its subprocess mock also intercepted source fingerprinting; correcting the test mock resolved it without changing runtime behavior.

A read-only metadata check on 7 December observed Python 3.12.16, vLLM 0.34.0, torch 2.14.0+cu132 and transformers 5.22.2; NVIDIA inventory was RTX 3080, driver 610.88, total 10,240 MiB. This check did not load weights, start vLLM, send inference or measure serving performance. Nineteen focused software tests passed. Local full-suite checks and revision-specific GitHub results are tracked in [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Limits and next acceptance

Matching local hashes proves equality with the recorded baseline, not independent model origin or a signature. The baseline did not record all Python/torch/transformers versions, so their historical equality cannot be established; new runs capture stability going forward. GPU name/driver/memory do not uniquely identify a physical board or establish free capacity, isolation, CUDA libraries, kernel determinism or production performance. Changes during execution that revert before the second snapshot are not detected. These checks do not authenticate evidence or enforce the frozen policy in the serving gateway.

Use the [existing future-only final-run commands](QUALITY-EXPERIMENT-2026-12-07.md#reproduce) only after actual review and authorization to resume the pending run. No production, enterprise or private staging acceptance is claimed. [Staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance) remain open.
