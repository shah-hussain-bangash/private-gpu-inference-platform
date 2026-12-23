# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

## Retained timeout audit

The [offline incident audit](docs/RETAINED-TIMEOUT-AUDIT.md) reads one pinned synthetic Actions archive with read-only permissions, verifies its digest/CRCs and publishes an allowlisted summary. Raw archive/logs are not republished. Successful inspection preserves the original blocking gate and is not execution attestation or production acceptance.

The retained audit also joins bounded filtered promotion traces by probe ID, revalidates rows and exports only allowlisted matching server fields/counts. Missing records remain bounded absence; marker contents, Pod filenames and raw logs are not published. See the audit guide's server-correlation scope.
