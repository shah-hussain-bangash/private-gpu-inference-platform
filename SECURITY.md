# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

## Synthetic-fixture failure metadata

The opt-in [fixture diagnostic path](docs/SAFE-FIXTURE-FAILURE-DIAGNOSTICS.md) exports only an allowlisted exception/base class, numeric caller elapsed time and delta-presence flag. It excludes exception text, URLs, credentials, headers and partial output. Private endpoint/model modes cannot enable the evaluator option; the environment declaration is not attestation. Optional diagnostic callbacks do not suppress cancellation.
