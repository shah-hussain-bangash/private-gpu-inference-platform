# RTX 3080 workstation rehearsal

On 4 December 2026, an operator ran the inference gateway against a real NVIDIA GeForce RTX 3080 (10 GiB dedicated VRAM) in Ubuntu on WSL2. The source revision under test was `2560abebc7cceb3bc26657175e7206b4f2f2d07c`. vLLM 0.34.0 served Qwen2.5-3B-Instruct-AWQ at model and tokenizer revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`, using a 1,024-token context, one active sequence, eager execution and a 0.55 GPU memory budget. The NVIDIA driver reported version 610.88. Both services bound to loopback. A direct chat completion returned HTTP 200 and the expected value.

The [machine-readable evidence archive](../evidence/rtx3080-workstation-2026-12-04.json) transcribes the session metrics, recovery checkpoints, all 222 evaluated case outcomes across 11 runs, and the model responses from the three diagnostic replays. Its provenance identifies it as a transcript-derived archive.

## Serving and recovery

The linked session and recovery reports used capture ID `723bd812a8fb495eb653438085a8be25`.

| Client requests in flight | Completed | Successful requests/s | p95 first streamed text | p95 completion |
| --- | ---: | ---: | ---: | ---: |
| 1 | 40/40 | 10.120 | 77.111 ms | 121.686 ms |
| 2 | 40/40 | 11.733 | 153.807 ms | 209.692 ms |

Four warm-ups completed per profile. The two-request profile measured queueing with one active model sequence. These short synthetic streaming probes matched 80/80 expected responses. The separate procurement evaluation used different cases. The device returned 15 telemetry samples with no errors. Sampled peaks were 44% utilization and 8,927 MiB device-wide memory usage, including other applications. No attributable cost was recorded.

The gateway stayed reachable while the operator stopped and restarted vLLM. The observer detected the outage and recorded the first successful matching inference 40.949 seconds later, with zero gateway-unavailable polls. This single observation includes operator restart time and polling delay.

## Procurement prompt experiments

Every reported request completed. The two output limits on the unmodified development prompt produced identical case outcomes. Other variants used 16 output tokens. V1 adds response-format instructions. V2 adds explicit evidence and abstention rules. The task-routed variant uses V1 for citation and V2 for extraction and abstention, using the fixture's category as the task input.

| Corpus | Prompt | English | Arabic | Total exact matches |
| --- | --- | ---: | ---: | ---: |
| Development | Baseline, 16 and 64 tokens | 4/9 | 3/9 | 7/18 |
| Development | V1 | 9/9 | 8/9 | 17/18 |
| Development | V2 | 6/9 | 6/9 | 12/18 |
| Development | Task-routed | 9/9 | 9/9 | 18/18 |
| Original holdout, later used for regression | Baseline | 10/12 | 4/12 | 14/24 |
| Original holdout, later used for regression | V1 | 10/12 | 8/12 | 18/24 |
| Regression | V2 | 11/12 | 9/12 | 20/24 |
| Regression | Task-routed | 11/12 | 10/12 | 21/24 |
| Fresh workstation challenge | Task-routed | 8/9 | 5/9 | 13/18 |

The fresh challenge used nine matched pairs introduced after freezing the task-routed prompt. The provisional criteria were at least 8/9 in each language and 3/3 each for citation and abstention in both languages. The candidate missed those criteria. English citation was 2/3 and Arabic citation was 1/3. Abstention was 3/3 in English and 2/3 in Arabic. The original holdout informed later prompt revisions and is now a regression set. These small synthetic results describe this workstation configuration.

| Fresh case | Expected | Observed |
| --- | --- | --- |
| `fresh-supplier-ar` | `VN-48` | `48` |
| `fresh-inspection-en` | `S46` | `S71` |
| `fresh-inspection-ar` | `S46` | `UNKNOWN` |
| `fresh-approval-ar` | `S64` | `F` |
| `fresh-confirmed-ar` | `76` | `UNKNOWN` |

The English inspection response chose a source label that appeared in the input but lacked the requested evidence. The proposed procurement adapter check should require a complete identifier when requested and verify that cited evidence supports the exact record, field and value. Unresolved responses should go to human review. The [citation verifier](../platform_local/citation_verification.py) checks a proposed source label against a canonical record ID, field and value. The application must supply reviewed facts from the current request's authorized source set independently of the model response. The model supplies the proposed label. Route every result other than `verified` to human review, including unresolved conflicts between sources. The verifier operates on structured facts. NAWA integration, a fresh end-to-end bilingual evaluation, and staging acceptance are pending.

## Paired replay on 5 December 2026

The same frozen synthetic cases were replayed against Qwen2.5-3B-Instruct-AWQ on the RTX 3080, with a 16-token output budget. All 72 requests completed. The [machine-readable reports](../evidence/rtx3080-workstation-challenge-replay-2026-12-05.json) contain per-case outcomes, language and category totals, and the evaluated code revision.

| Prompt variant | English exact matches | Arabic exact matches | Quality gate |
| --- | ---: | ---: | --- |
| baseline | 5/9 | 2/9 | Missed |
| v1 | 8/9 | 4/9 | Missed |
| v2 | 7/9 | 4/9 | Missed |
| task-routed | 8/9 | 5/9 | Missed |

The task-routed variant reproduced the previous result. It matched 2/3 English citations and 1/3 Arabic citations. The provisional gate requires at least 8/9 exact matches and all citation and abstention cases in each language. Keep model promotion blocked on this evidence. The newer `procurement-bilingual` variant in [draft PR #12](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/12) still needs a paired GPU run. Test promising changes on a new blinded set before drawing conclusions about generalization.

## Reproduce

Use the [GPU rehearsal guide](GPU-REHEARSAL.md) with the pinned workstation settings above. Start the gateway and supply its disposable application token through the environment. Run the same evaluator against `bilingual-v1`, `bilingual-holdout-v1`, or `bilingual-workstation-challenge-v1`. The command below records the revision that performs the replay. The table above transcribes the operator's earlier results at the stated source revision.

```bash
python -m rehearsal.evaluate --origin http://127.0.0.1:8002 \
  --label rtx3080-challenge --revision "$(git rev-parse HEAD)" \
  --environment operator-approved-endpoint \
  --dataset bilingual-workstation-challenge-v1 --prompt-variant task-routed \
  --max-output-tokens 16
```

The runner records exact matches by language and category and fingerprints the non-default prompt rules. Use the [session evidence guide](SESSION-EVIDENCE.md) and [recovery drill](RECOVERY-DRILL.md) for fresh performance measurements. [Production readiness](PRODUCTION-READINESS.md) tracks deployment acceptance separately.

## Test the bilingual prompt candidate

The `procurement-bilingual` variant gives English and Arabic instructions for each task. It asks for full identifiers, citations that explicitly support the requested fact and `UNKNOWN` only when the evidence is missing or the conflict remains unresolved. The evaluator selects the instructions from the task category. The frozen cases, expected values, strict scorer and default prompt stay the same. This variant changes the instructions sent to the model. Runtime source verification remains a separate implementation task.

Capture both runs from the same checkout and GPU session. Keep the workstation settings and 16-token output budget fixed. Use the command above with `--prompt-variant task-routed` for the control and save its JSON to `control.json`. Repeat with `--prompt-variant procurement-bilingual` and save its JSON to `candidate.json`. Compare both with the archived baseline using the command below. Report any drift in the control and publish measured candidate counts, recoveries and regressions by language. Use unseen cases to measure generalisation because the archived misses guided these instructions.

**Candidate GPU result** Pending.

## Compare a candidate run

Save the evaluator's JSON output to a local file such as `candidate.json`. Then run:

```bash
python -m rehearsal.compare_workstation_challenge candidate.json
```

Omitting the file prints the archived baseline with the candidate column marked pending. The comparator checks the candidate dataset hash and case inventory, then reports exact matches and the original quality criteria by language. It also lists cases that recovered or regressed. Match the hardware, serving settings and token budget when comparing model or prompt changes. The baseline is a transcript of the earlier workstation run. Its five known misses are useful regression targets, and a new blinded set is needed to measure generalization after tuning.
