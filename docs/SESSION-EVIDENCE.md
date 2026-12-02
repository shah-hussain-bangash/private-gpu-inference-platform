# Session evidence capture

## Purpose and provenance

Use the session command against a gateway that reports an upstream-healthy serving path. It runs a sequential baseline and a concurrent profile, captures warm-up outcomes, and writes one JSON report. The report identifies the supplied code, model and runtime revisions and keeps completed requests, failures, latency and exact-match counts by language visible.

| Mode | Evidence |
| --- | --- |
| Fixture | HTTP integration and report generation with a vLLM-compatible test server. The report carries `protocol-fixture-no-gpu` provenance and leaves telemetry and cost empty. |
| GPU | Benchmark results and periodic `nvidia-smi` samples for an operator-selected physical GPU. Confirm independently that the selected device is the one serving the requests and that no unrelated load affects the samples. |

## Run after gateway setup

For a GPU-free run covering both benchmark and recovery, use the [one-command loopback rehearsal](LOOPBACK-REHEARSAL.md). For session capture alone, use a protocol fixture behind the vLLM gateway factory. Set the usual disposable gateway token. Supply `GIT_REVISION` as the full commit used in the run.

```bash
python3 -m platform_local.session --fixture --label local-fixture --revision "$GIT_REVISION" \
  --model-revision fixture --runtime-revision fixture-server --requests 8 --warmup 2 > fixture-session.json
```

For a GPU run, use the approved model and serving runtime from the [GPU rehearsal guide](GPU-REHEARSAL.md). Run the capture where `nvidia-smi` can see the serving GPU. Supply its physical UUID, and record the model revision and runtime version or container digest. Set concurrency no higher than the gateway admits for the comparison profile.

```bash
python3 -m platform_local.session --gpu-uuid "$GPU_UUID" --label approved-gpu-session \
  --revision "$GIT_REVISION" --model-revision "$MODEL_REVISION" --runtime-revision "$RUNTIME_REVISION" \
  --requests 40 --concurrency 2 --warmup 4 > gpu-session.json
```

The command exits with a nonzero status for an incomplete measured profile. Retain the JSON for failure analysis. It does not elevate a fixture result to GPU evidence. Record a separate [recovery drill](RECOVERY-DRILL.md) using the same environment and cross-reference the session capture ID.

A compatible approved managed endpoint uses the same command with `--managed` instead of a GPU UUID. For comparable attributable charges, see the [hosting comparison](HOSTING-COMPARISON.md) and set `--cost-scope` together with amount, currency and basis.

## Interpret the report

GPU readings include the device model, driver, total memory, pre- and post-profile snapshots, sampled peak memory and utilization, sample count and errors. Sampling pauses up to half a second between queries. Short runs may complete before an in-window sample is collected, in which case in-window peaks stay empty. Observed peaks are sampled values, and telemetry is aggregate for the selected device. Record GPU isolation and actual serving allocation separately.

If the total session charge is already known, set `--cost-amount`, `--cost-currency`, and `--cost-basis` together. The optional value is an operator declaration and may cover provisioning and cleanup beyond the benchmark windows. Keep the receipt and its cost boundary separately. Calculate comparable cost per successful request only for equivalent, attributable windows.

## Local evidence

All 25 automated tests passed. A separate CLI run over loopback used the gateway and a vLLM-compatible fixture in distinct HTTP processes. It completed all 16 measured requests across concurrency 1 and 2, with eight Arabic and eight English requests. The report was fixture-labelled and emitted no GPU telemetry or cost. Real NVIDIA telemetry, model performance and costs still require an approved GPU environment.

Reference · [NVIDIA System Management Interface](https://docs.nvidia.com/deploy/nvidia-smi/)
