"""Validate cooperative SQLite copy budgets shared by backup and restore tools."""

import math


def copy_timeout_seconds(value) -> float:
    """Validate the cooperative copy budget before opening any database."""
    try:
        seconds = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Copy timeout must be finite and greater than zero, at most 300 seconds.") from None
    if isinstance(value, bool) or not math.isfinite(seconds) or not 0 < seconds <= 300:
        raise ValueError("Copy timeout must be finite and greater than zero, at most 300 seconds.")
    return seconds
