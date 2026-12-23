# Private GPU versus managed hosting review

The comparator consumes two session reports and their linked bilingual evaluations. It screens the endpoints against an agreed release standard and compares attributable costs when both qualify. The CLI runs offline from the four saved JSON files.

## Capture comparable evidence

1. Before testing, agree the minimum exact-match rate **for each language**, the maximum concurrent p95 time to first streamed text delta, and the minimum concurrent successful requests per second. Identify the approved workload and regions. Pin and document the model, version, runtime and serving settings of each endpoint.
2. Capture the private session with the [session evidence tool](SESSION-EVIDENCE.md) in GPU mode. Capture the managed session with `--managed` against an approved compatible rehearsal gateway. Both gateways must expose the session runner's readiness and streaming contract. A managed service that lacks these interfaces needs an approved adapter before this workflow applies. The mode records an operator declaration.
3. Use the same Git revision, load settings and warm-up counts for both. Run the [bilingual evaluator](BILINGUAL-EVALUATION.md) on each endpoint using the same corpus and threshold, with that session's `--capture-id`. Record the model/runtime association during capture. The comparator can validate metadata and link IDs, while deployment identity and data boundaries require operator verification.
4. For a cost comparison, record actual attributable charges in the same currency with the same `--cost-scope`. Define which resources and time windows the scope includes, including setup, warm-up and idle time treatment. Keep the receipts. A scope label is an operator declaration, and the tool does not verify invoices. When units or scope differ or a charge is an estimate, cost remains unverified.

```bash
python3 -m rehearsal.compare_hosting \
  --private-session private-session.json --private-quality private-quality.json \
  --managed-session managed-session.json --managed-quality managed-quality.json \
  --max-p95-first-delta-ms "$AGREED_P95_MS" --min-throughput "$AGREED_REQUESTS_PER_SECOND"
```

## Read the decision

Each endpoint must complete both load profiles and the full bilingual evaluation, meet the quality threshold independently for Arabic and English, and meet both concurrent performance thresholds. If both qualify and costs are comparable, the report identifies the lower measured cost per 1,000 successful benchmark requests. A cost advantage is scoped to those workloads and test windows. If only one qualifies, the report identifies it on technical grounds and preserves the failed criteria. The command rejects reports labelled as protocol fixtures and mismatched evaluation inputs. It exits with status 1 if neither endpoint qualifies and status 2 for invalid evidence.

Review availability, operational ownership, data handling, capacity and uncertainty before adopting either option. A lower measured test cost is one input to a hosting decision.

## Evidence status

All 40 local tests passed. A separate CLI smoke test with invented test inputs covered the comparison and confirmed that a fixture-labelled report is refused. No private GPU or managed-service performance or cost comparison has been measured.

## Load-answer correctness

[Recorded probe answers and language mix](LOAD-PROBE-CORRECTNESS.md) now constrain hosting eligibility and advisory capacity separately from completion. Standard profiles require per-language `exact_match` counts; ineligible endpoints cannot support normalized cost comparison. This is summary consistency, not model, billing or production acceptance.

[Performance-summary consistency](LOAD-PERFORMANCE-CONSISTENCY.md) now requires recorded elapsed time and reconciles rate/count/latency using capture-rounding bounds. Contradictions are invalid input; this does not authenticate measurements or change performance targets.

[Quality-summary validation](QUALITY-SUMMARY-VALIDATION.md) now requires integer language counts and positive quality minima; equivalent decimal representations match without losing significant precision. This does not change frozen final criteria or establish independent quality acceptance.
