"""Validate reported accounting units; this does not attest model tokenization."""


def token_count(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("Invalid token count.")
    return value


def validated_usage(value, prompt_tokens=None):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Invalid usage report.")
    try:
        usage = {key: token_count(value[key]) for key in
                 ("prompt_tokens", "completion_tokens", "total_tokens")}
    except KeyError:
        raise ValueError("Incomplete usage report.") from None
    if usage["total_tokens"] != usage["prompt_tokens"] + usage["completion_tokens"]:
        raise ValueError("Inconsistent usage report.")
    if prompt_tokens is not None and usage["prompt_tokens"] != prompt_tokens:
        raise ValueError("Usage differs from preflight prompt count.")
    return usage
