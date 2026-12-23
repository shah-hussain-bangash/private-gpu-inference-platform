# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

## Local release probe completion

A nonblank prefix is insufficient for local candidate approval: the probe now requires both bounded backend invocations to finish successfully. Late errors/truncation block promotion; existing role/generation controls remain. Backend cancellation is cooperative, and this is not artifact attestation or model-quality approval. See [probe contract](docs/COMPLETE-LOCAL-RELEASE-PROBES.md).

## Local release approval lifecycle

An admitted local revalidation clears prior approval before awaiting the candidate, and overlapping validations are rejected. Cancellation leaves approval pending; operators must validate again before promotion. This in-process control does not coordinate serving replicas. See [revalidation scope and tests](docs/LOCAL-REVALIDATION.md).
