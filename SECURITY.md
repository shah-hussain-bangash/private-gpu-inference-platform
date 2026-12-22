# Security policy

Use **Security → Report a vulnerability** for private GitHub reporting if the option is available. Otherwise, contact [Shah Hussain Bangash on LinkedIn](https://www.linkedin.com/in/shah-hussain-bangash-8b3b87141/) to arrange a private reporting channel before sharing details.

Include the affected commit, gateway or console component, expected and observed behavior, impact, and minimal reproduction steps using synthetic values. Omit credentials, inference prompts, customer records and private deployment details.

Use a checkout or environment you control for reproduction. The CPU operations demo uses synthetic fixtures, and the [operations guide](docs/OPERATIONS.md) describes deployment isolation, credential roles and data handling.

## Release report decoding

The direct bilingual release CLI rejects duplicate JSON keys and non-finite values before assessment and emits a generic invalid-input error without report fragments or file paths. This does not authenticate evidence or bound parser resources. See [release JSON scope](docs/STRICT-RELEASE-JSON.md).
