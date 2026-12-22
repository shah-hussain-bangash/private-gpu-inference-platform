# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

[Strict readiness callbacks](docs/STRICT-READINESS-CONTRACT.md) reject non-boolean health declarations and classify ordinary probe faults as unready. Warnings omit returned payloads and raw exception details; cancellation propagates. This does not attest loaded model identity or provide hard process containment.
