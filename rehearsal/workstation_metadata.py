"""Bounded short-lived metadata helpers; no inference or existing-service signals."""

import subprocess


def capture_metadata(command, *, timeout_seconds=15):
    return subprocess.check_output(command, text=True, timeout=timeout_seconds,
                                   stderr=subprocess.DEVNULL).strip()
