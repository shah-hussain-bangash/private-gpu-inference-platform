"""Owned POSIX process fixtures; no Kubernetes, WSL or serving processes."""

import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == 'nt', 'POSIX timeout/process fixtures; no WSL startup on Windows.')
class CorrelationCaptureBoundsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.scripts = self.root / 'rehearsal'; self.scripts.mkdir()
        self.binary = self.root / 'bin'; self.binary.mkdir()
        for name in ('collect_correlation.sh', 'collect_correlation_body.sh'):
            (self.scripts / name).write_bytes((ROOT / 'rehearsal' / name).read_bytes())
        self.write(self.scripts / 'collect_network_counters.sh', 'echo counters-retained')
        self.write(self.binary / 'kubectl', '''
if [ "$1" != --request-timeout=5s ]; then exit 90; fi
shift
printf '%s\\n' "$*" >> "$CAPTURE_ROOT/commands"
case "$*" in
  'config current-context') echo "${CAPTURE_CONTEXT:-kind-inference-cpu-admission}" ;;
  'config view '*) echo "${CAPTURE_SERVER:-https://127.0.0.1:12345}" ;;
  '-n gpu-rehearsal get pods -o name')
    if [ "${CAPTURE_HANG:-}" = inventory ]; then exec sleep 30; fi
    i=1; while [ "$i" -le "${CAPTURE_PODS:-0}" ]; do echo "pod/fixture-$i"; i=$((i+1)); done ;;
esac
''')
        self.timeout = shutil.which('timeout')
        self.assertIsNotNone(self.timeout)

    def write(self, path, content):
        path.write_text('#!/bin/sh\n' + content + '\n')
        path.chmod(0o700)

    def run_capture(self, **env):
        return subprocess.run(['/bin/bash', str(self.scripts / 'collect_correlation.sh'),
                               str(self.root / 'capture with spaces')], cwd=self.root,
                              env={**os.environ, 'CAPTURE_ROOT': str(self.root),
                                   'PATH': str(self.binary) + os.pathsep + os.environ['PATH'],
                                   'PYTHONPATH': str(ROOT), **env},
                              text=True, capture_output=True, timeout=15)

    def accelerated_timeout(self):
        # Exercise the production wrapper with real process-group timeout behavior;
        # the owned shim shortens only fixture durations, not production constants.
        self.write(self.binary / 'timeout', '''
printf '%s\\n' "$*" >> "$CAPTURE_ROOT/timeouts"
if [ "$1" = --signal=KILL ]; then
  [ "$2" = 45s ] || exit 91
  shift 2
  exec "''' + self.timeout + '''" --signal=KILL 2s "$@"
fi
[ "$1" = --foreground ] && [ "$2" = --kill-after=1s ] && [ "$3" = 6s ] || exit 92
shift 3
exec "''' + self.timeout + '''" --foreground --kill-after=0.2s 0.2s "$@"
''')

    def test_normal_capture_preserves_destination_and_command_deadlines(self):
        self.accelerated_timeout()
        result = self.run_capture()
        self.assertEqual(result.returncode, 0, result.stderr)
        destination = self.root / 'capture with spaces'
        self.assertFalse((destination / 'capture-pending.txt').exists())
        self.assertEqual((destination / 'network-counters.jsonl').read_text().strip(), 'counters-retained')
        timeouts = (self.root / 'timeouts').read_text().splitlines()
        self.assertTrue(timeouts[0].startswith('--signal=KILL 45s bash '))
        self.assertTrue(all(line.startswith('--foreground --kill-after=1s 6s kubectl --request-timeout=5s ') for line in timeouts[1:]))

    def test_hung_counter_child_expires_with_partial_evidence(self):
        self.accelerated_timeout()
        self.write(self.scripts / 'collect_network_counters.sh', '''
echo partial-counters
sleep 30
echo should-not-complete > "$CAPTURE_ROOT/late-write"
''')
        start = time.monotonic()
        result = self.run_capture()
        self.assertEqual(result.returncode, -signal.SIGKILL, result.stderr)
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual((self.root / 'capture with spaces/network-counters.jsonl').read_text().strip(),
                         'partial-counters')
        self.assertFalse((self.root / 'late-write').exists())
        self.assertFalse((self.root / 'capture with spaces/pods.tsv').exists())
        self.assertTrue((self.root / 'capture with spaces/capture-pending.txt').exists())

    def test_kubernetes_read_timeout_is_visible_and_bounded(self):
        self.accelerated_timeout()
        result = self.run_capture(CAPTURE_HANG='inventory')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Kubernetes read timed out; capture incomplete', result.stderr)
        self.assertTrue((self.root / 'capture with spaces/capture-pending.txt').exists())
        self.assertTrue((self.root / 'capture with spaces/network-counters.jsonl').exists())

    def test_owned_term_ignoring_capture_is_forced_to_exit(self):
        self.accelerated_timeout()
        self.write(self.scripts / 'collect_network_counters.sh', '''
trap '' TERM
echo partial-before-forced-stop
while :; do sleep 30; done
''')
        result = self.run_capture()
        self.assertEqual(result.returncode, -signal.SIGKILL, result.stderr)
        self.assertEqual((self.root / 'capture with spaces/network-counters.jsonl').read_text().strip(),
                         'partial-before-forced-stop')

    def test_pod_log_inventory_stops_after_sixteen_and_reports_partial_capture(self):
        result = self.run_capture(CAPTURE_PODS='17')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('inventory exceeded 16', result.stderr)
        logs = [line for line in (self.root / 'commands').read_text().splitlines() if ' logs ' in line]
        self.assertEqual(len(logs), 32)
        self.assertFalse(any('fixture-17 ' in line for line in logs))

    def test_wrong_cluster_is_refused_before_writing_capture(self):
        result = self.run_capture(CAPTURE_CONTEXT='some-other-cluster')
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / 'capture with spaces').exists())

    def test_preexisting_pending_capture_is_refused_without_overwriting_marker(self):
        destination = self.root / 'capture with spaces'; destination.mkdir()
        marker = destination / 'capture-pending.txt'; marker.write_text('previous incomplete capture')
        result = self.run_capture()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(marker.read_text(), 'previous incomplete capture')
        self.assertFalse((destination / 'network-counters.jsonl').exists())

    def test_remote_cluster_endpoint_is_refused_before_writing_capture(self):
        result = self.run_capture(CAPTURE_SERVER='https://example.invalid:443')
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / 'capture with spaces').exists())


if __name__ == '__main__':
    unittest.main()
