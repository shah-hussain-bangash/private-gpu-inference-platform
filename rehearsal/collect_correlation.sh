#!/usr/bin/env bash
# Bound the collector group, including its ordinary diagnostic child processes.
# GNU timeout returns nonzero on expiry; callers retain their original gate result.
set -euo pipefail
script_directory="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec timeout --signal=TERM --kill-after=2s 45s bash "$script_directory/collect_correlation_body.sh" "$@"
