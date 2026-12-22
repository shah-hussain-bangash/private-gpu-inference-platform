# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

[Finite gateway startup settings](docs/FINITE-GATEWAY-SETTINGS.md) reject nonfinite deadlines and non-integer admission limits before serving. This closes an operator-configuration gap; it adds no request queue or unauthenticated attack claim and does not make noncooperative operations preemptible.

[Release refresh coordination](docs/RELEASE-REFRESH-COALESCING.md) serializes snapshot loads and preserves one pending refresh flag after commands. Server role, generation and release gates remain unchanged. The regression withholds only a synthetic browser fetch and restores it in finally; no credential or inference payload logging is added.
