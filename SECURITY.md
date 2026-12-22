# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

[Streaming delivery bounds](docs/STREAM-DELIVERY-BOUND.md) apply the existing outer deadline to local, memory and shared workload modes. Expiry can leave a partial response; client success requires a terminal outcome. Cooperative cleanup is not remote-worker abort acknowledgement or hard process containment.
