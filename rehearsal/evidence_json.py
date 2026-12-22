"""Unambiguous finite JSON decoding for direct quality-decision CLI inputs."""

import json


def _reject_constant(_value):
    raise ValueError('Invalid quality evidence JSON.')


def _unique_object(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError('Invalid quality evidence JSON.')
        result[key] = value
    return result


def strict_loads(raw):
    """Reject duplicate decoded keys, NaN/infinities and float overflow at any depth."""
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
        json.dumps(value, allow_nan=False)  # parse_constant does not catch 1e999 -> inf.
    except (ValueError, TypeError, RecursionError):
        raise ValueError('Invalid quality evidence JSON.') from None
    return value
