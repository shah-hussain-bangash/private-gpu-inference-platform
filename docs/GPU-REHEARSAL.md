# vLLM serving and benchmark rehearsal

## Verification recorded so far

Fourteen automated tests passed. A separate loopback exercise used two Uvicorn processes, with the gateway proxying to a vLLM-compatible HTTP fixture. The benchmark completed 12 of 12 requests at concurrency 2. The fixture returned the expected text on six English and six Arabic requests. These checks validate protocol handling and the benchmark path. Real vLLM, model quality, GPU utilization, cost and recovery time are pending.

The normal local factory still supports the deterministic promotion and rollback exercise. The vLLM factory has one operator-configured serving origin and model. Release endpoints are disabled for that factory until a real release-control path is verified. The gateway alias remains `local-test` in this rehearsal. It preserves upstream token-fragment spacing, forwards the token limit, and classifies a truncated stream as failed.

## Prepare one approved GPU session

The steps below cover a single host. Use the [Kubernetes rehearsal](KUBERNETES-REHEARSAL.md) when you have access to an approved cluster.

1. Record the spending ceiling, time window, teardown owner, GPU and memory size, runtime and driver versions, pinned vLLM release, model and tokenizer revision, model license, test revision and approved processing environment. Select a model that fits the GPU and supports chat completions.
2. On the same host, bind the vLLM server to loopback and start it with the approved model and pinned revision. Set `VLLM_API_KEY` in the vLLM process environment if using an upstream token.

   ```bash
   vllm serve "$APPROVED_MODEL" --revision "$MODEL_REVISION" --host 127.0.0.1 --port 8001
   ```

3. In a second shell with this repository's dependencies installed, set a disposable gateway token and configure the operator-approved origin and model. If vLLM has an API key, set `VLLM_UPSTREAM_TOKEN` to the same value using your approved secret-handling procedure. Keep the serving port private. vLLM's API key protects only certain endpoints and is not a network boundary.

   ```bash
   export VLLM_ORIGIN=http://127.0.0.1:8001
   export VLLM_MODEL="$APPROVED_MODEL"
   export GATEWAY_MAX_CONCURRENT=2
   python3 -m uvicorn platform_local.vllm_backend:create_vllm_app --factory --host 127.0.0.1 --port 8000
   ```

   The gateway checks the upstream health endpoint for readiness. Verify an actual generation before measuring. Remote origins require HTTPS and operator-approved network isolation. Neither incoming request data nor a model alias can select an upstream URL.
4. Run comparable benchmark profiles. The [session capture](SESSION-EVIDENCE.md) command records both profiles and samples a selected NVIDIA device when available. The exact-match score uses two synthetic prompt fixtures and is a smoke check, not a representative bilingual evaluation. Record warm-up outcomes. Run the [frozen bilingual evaluation](BILINGUAL-EVALUATION.md) and agree thresholds before a hosting comparison.

   ```bash
   python3 -m platform_local.benchmark --label gpu-baseline --requests 40 --concurrency 1 --warmup 4 > gpu-baseline.json
   python3 -m platform_local.benchmark --label gpu-concurrent --requests 40 --concurrency 2 --warmup 4 > gpu-concurrent.json
   ```

   Reports provide successful requests per second, p95 time to first streamed text delta and p95 completion time for completed requests, outcome counts, and exact matches against all attempts by language. The exit code is nonzero if measured transport or generation requests fail. Record GPU utilization and memory with the environment's GPU telemetry, plus actual session cost and workload parameters separately.
5. Use the [serving recovery drill](RECOVERY-DRILL.md) to verify baseline inference, observe the serving process becoming unavailable, and capture the first completed inference after restart. Rehearse sequential rollback to the prior approved model revision only if time and approval permit. Record test gaps and tear down billable resources promptly.

Reference · [vLLM OpenAI-compatible server](https://docs.vllm.ai/en/latest/serving/online_serving/openai_compatible_server/)
