#!/usr/bin/env bash
# Bound the collector group, including its ordinary diagnostic child processes.
# Hard expiry stops the owned diagnostic group; prefixes may be partial.
set -euo pipefail
script_directory="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec timeout --signal=KILL 45s bash "$script_directory/collect_correlation_body.sh" "$@"
