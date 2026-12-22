# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

[Finite gateway startup settings](docs/FINITE-GATEWAY-SETTINGS.md) reject nonfinite deadlines and non-integer admission limits before serving. This closes an operator-configuration gap; it adds no request queue or unauthenticated attack claim and does not make noncooperative operations preemptible.

[Release refresh coordination](docs/RELEASE-REFRESH-COALESCING.md) serializes snapshot loads and preserves one pending refresh flag after commands. Server role, generation and release gates remain unchanged. The regression withholds only a synthetic browser fetch and restores it in finally; no credential or inference payload logging is added.

[Strict readiness callbacks](docs/STRICT-READINESS-CONTRACT.md) reject non-boolean health declarations and classify ordinary probe faults as unready. Warnings omit returned payloads and raw exception details; cancellation propagates. This does not attest loaded model identity or provide hard process containment.

[Streaming delivery bounds](docs/STREAM-DELIVERY-BOUND.md) apply the existing outer deadline to local, memory and shared workload modes. Expiry can leave a partial response; client success requires a terminal outcome. Cooperative cleanup is not remote-worker abort acknowledgement or hard process containment.

[Memory request ownership](docs/MEMORY-REQUEST-OWNERSHIP.md) prevents repeated/unknown internal completion calls from releasing another active request's local capacity. IDs remain server-generated and fresh per logical request; this is not identity verification, cross-process deduplication or an unauthenticated HTTP attack claim.

[Exact bilingual threshold arithmetic](docs/EXACT-BILINGUAL-THRESHOLDS.md) prevents ambient rounding/underflow from weakening newly computed generic quality decisions. It changes no declared criterion or case result and does not authenticate reports, approve labels or rewrite stored release state.

## Upstream completion integrity

The vLLM adapter rejects choices after a finish signal and validates a single choice before exposing its frame text. Earlier streamed text cannot be retracted; these checks do not attest model identity or validate all upstream metadata. See the [finish-state contract](docs/VLLM-FINISH-STATE.md).

## Recovery evidence correctness

A completed response alone does not establish recovery. The observer requires a correct known answer before and after an observed upstream-unready interval, records failed/inexact attempts without answer text, and distinguishes its own deadline from external cancellation. See [scope and evidence limits](docs/CORRECT-ANSWER-RECOVERY.md).

## Release report decoding

The direct bilingual release CLI rejects duplicate JSON keys and non-finite values before assessment and emits a generic invalid-input error without report fragments or file paths. This does not authenticate evidence or bound parser resources. See [release JSON scope](docs/STRICT-RELEASE-JSON.md).
