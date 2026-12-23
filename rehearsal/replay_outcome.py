"""Distinguish a pinned historical regression replay from an invalid setup."""

from hashlib import sha256
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / 'evidence/load-correctness-parent-replay-2026-12-16.py'
REPLAY_SHA256 = 'f7e6b1880dffc03b93cc8c9742434fd1e0bf423cab85340c06be4d6a49dde334'


def invalid(reason):
    return 2, dict(schema_version=1, outcome='invalid-or-unconfirmed-replay', reason=reason,
                   release_decision='not evaluated', workload_authority='none')


def classify(code, stdout, stderr):
    if type(code) is not int or not isinstance(stdout, bytes) or not isinstance(stderr, bytes):
        return invalid('invalid-process-result')
    if len(stdout) + len(stderr) > 2_000_000:
        return invalid('output-limit-exceeded')
    text = stderr.decode('utf-8', errors='replace')
    runs = re.findall(r'(?m)^Ran (\d+) tests in [\d.]+s\r?$', text)
    failures = re.findall(r'(?m)^FAILED \(failures=(\d+), errors=(\d+)\)\r?$', text)
    if code != 1 or stdout.strip() or runs != ['10'] or failures != [('17', '3')]:
        return invalid('expected-test-inventory-or-result-not-observed')
    return 1, dict(schema_version=1, outcome='expected-regressions-reproduced', baseline_still_fails=True,
                   tests=10, failed_subcases=17, error_subcases=3, stderr_sha256=sha256(stderr).hexdigest(),
                   release_decision='not evaluated', workload_authority='none')


def run(checkout=None):
    try:
        root = ROOT if checkout is None else Path(checkout).resolve()
        script = root / REPLAY.relative_to(ROOT)
        if not script.resolve().is_relative_to(root):
            return invalid('replay-outside-checkout')
        if sha256(script.read_bytes()).hexdigest() != REPLAY_SHA256:
            return invalid('replay-source-mismatch')
        result = subprocess.run([sys.executable, str(script)], cwd=root, capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        return invalid('replay-timeout')
    except (OSError, ValueError, subprocess.SubprocessError):
        return invalid('replay-unavailable')
    return classify(result.returncode, result.stdout, result.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, default=ROOT,
                        help='Existing trusted publication checkout; never fetched, created or changed.')
    args = parser.parse_args(argv)
    code, result = run(args.checkout)
    print(json.dumps(result, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
