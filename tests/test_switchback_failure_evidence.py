"""Retained synthetic failure replay and owned shell capture checks; no cluster."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from rehearsal.evaluate import DATASETS
from rehearsal.release_gate import assess
from rehearsal.trace_gateway import PREFIX, filter_records


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'evidence/kubernetes-switchback-failure-50007490994.zip'
MERGE = 'd28c8b5a0e8aea43486eb62d74c4dda4583ac17e'
PROBE = '9bf1c20f3ce847a782580170869616ed'


class SwitchbackFailureTests(unittest.TestCase):
    def test_original_switchback_timeout_still_blocks(self):
        with zipfile.ZipFile(ARCHIVE) as archive:
            original = json.loads(archive.read('release-stream-switchback.json'))
        result = assess(original['report'], dataset_path=DATASETS['bilingual-holdout-v1'],
                        revision=MERGE, environment='protocol-fixture', max_output_tokens=16,
                        minima={'en': '1', 'ar': '1'})
        self.assertEqual(result, original['gate'])
        self.assertEqual(result['decision'], 'block')
        self.assertEqual(result['by_language']['en']['completed'], 11)
        self.assertEqual(result['by_language']['ar']['completed'], 12)
        failures = [c for c in original['report']['cases'] if c['outcome'] != 'completed']
        self.assertEqual(len(failures), 1)
        row = failures[0]
        self.assertEqual((row['id'], row['outcome'], row['exact_match']),
                         ('holdout-supplier-01-en', 'client_timeout', False))
        self.assertEqual(row['diagnostic']['probe_id'], PROBE)
        event = row['diagnostic']['events'][-1]
        self.assertEqual(event['event'], 'connection.connect_tcp.failed')
        self.assertEqual(event['exception_type'], 'ConnectTimeout')
        self.assertEqual(event['elapsed_ms'], 5006.2054)

    def test_retained_final_traces_do_not_contain_failed_probe_receipt(self):
        with zipfile.ZipFile(ARCHIVE) as archive:
            traces = [n for n in archive.namelist() if n.startswith('correlation-final/')]
            self.assertEqual(len(traces), 4)
            for name in traces:
                trace = json.loads(archive.read(name))
                self.assertEqual(trace['rejected_or_overflow_rows'], 0)
                self.assertTrue(trace['records'])
                self.assertFalse(any(r['probe_id'] == PROBE for r in trace['records']))
                filtered = filter_records(PREFIX + json.dumps(r) for r in trace['records'])
                self.assertEqual(filtered['records'], trace['records'])
        # Absence in bounded exported logs cannot establish non-receipt or cause.

    def test_selected_original_bytes_remain_immutable(self):
        self.assertEqual(sha256(ARCHIVE.read_bytes()).hexdigest(),
                         'a2e443dd7018a4e3707c0bfe3d0bb503a13f71bcc94376170c4f8834e0a4fccb')
        with zipfile.ZipFile(ARCHIVE) as archive:
            self.assertEqual(len(archive.namelist()), 5)
            self.assertIn('release-stream-switchback.json', archive.namelist())
            self.assertFalse(any('..' in Path(n).parts for n in archive.namelist()))


@unittest.skipIf(os.name == 'nt', 'POSIX shell stub execution; no WSL startup on Windows.')
class ReleaseCaptureShellTests(unittest.TestCase):
    def exercise(self, stage, observation=0, capture=0, scenario='pod-loss', decision='block'):
        source = (ROOT / 'rehearsal/kind_network.sh').read_text()
        # Execute the actual production function with owned command stubs, not a cluster.
        function = source.split('observe_release() {', 1)[1].split('\nread_decision()', 1)[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = '''set -euo pipefail
release_dir=$1
stage=$2
observation=$3
capture=$4
scenario=$5
decision=$6
service_ip=fixture
GITHUB_SHA=fixture
kubectl() { cat >/dev/null; printf '{}'; return "$observation"; }
bash() { printf '%s\\n' "$*" >> "$release_dir/calls"; return "$capture"; }
read_decision() { printf '%s\\n' "$decision"; }
observe_release() {''' + function + '''
observe_release "$stage"
'''
            result = subprocess.run(['bash', '-c', script, 'capture-test', str(root), stage,
                                     str(observation), str(capture), scenario, decision],
                                    capture_output=True, text=True, timeout=10)
            calls = (root / 'calls').read_text() if (root / 'calls').exists() else ''
            self.assertTrue((root / ('release-' + stage + '.json')).exists())
            return result, calls

    def test_held_and_later_gate_stages_capture_before_return(self):
        for stage in ('stream-promotion', 'stream-switchback', 'after-retirement',
                      'before-pod-loss', 'after-pod-loss'):
            with self.subTest(stage=stage):
                result, calls = self.exercise(stage)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('release-' + stage + '-correlation', calls)

    def test_passing_gate_does_not_add_capture_in_held_stream_timing_window(self):
        result, calls = self.exercise('stream-switchback', decision='allow')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, '')

    def test_capture_failure_does_not_change_successful_observation(self):
        result, _ = self.exercise('stream-switchback', capture=17)
        self.assertEqual(result.returncode, 0)
        self.assertIn('capture incomplete', result.stderr)

    def test_observation_failure_is_preserved_after_capture_failure(self):
        result, calls = self.exercise('stream-switchback', observation=23, capture=17)
        self.assertEqual(result.returncode, 23)
        self.assertIn('release-stream-switchback-correlation', calls)

    def test_existing_replacement_capture_remains_separate(self):
        result, calls = self.exercise('candidate')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('replacement-candidate-correlation', calls)

    def test_worker_loss_does_not_use_admission_cluster_collector(self):
        result, calls = self.exercise('stream-switchback', scenario='worker-loss')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, '')

    def test_early_promotion_blocked_gates_capture_before_return(self):
        for stage in ('promotion-preflight', 'promotion-live', 'promotion-restored'):
            with self.subTest(stage=stage):
                result, calls = self.exercise(stage)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('release-' + stage + '-correlation', calls)

    def test_early_promotion_passing_gates_do_not_capture(self):
        for stage in ('promotion-preflight', 'promotion-live', 'promotion-restored'):
            with self.subTest(stage=stage):
                result, calls = self.exercise(stage, decision='allow')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, '')

    def test_early_promotion_capture_failure_preserves_observation_status(self):
        for observation, decision in ((0, 'block'), (23, 'allow')):
            with self.subTest(observation=observation, decision=decision):
                result, calls = self.exercise('promotion-restored', observation=observation,
                                              capture=17, decision=decision)
                self.assertEqual(result.returncode, observation, result.stderr)
                self.assertIn('capture incomplete', result.stderr)
                self.assertIn('release-promotion-restored-correlation', calls)

    def test_early_promotion_worker_loss_does_not_use_admission_collector(self):
        for stage in ('promotion-preflight', 'promotion-live', 'promotion-restored'):
            with self.subTest(stage=stage):
                result, calls = self.exercise(stage, scenario='worker-loss')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, '')

    def test_collector_retains_fixed_held_stream_phase_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / 'bin'; binary.mkdir()
            kubectl = binary / 'kubectl'
            kubectl.write_text('''#!/bin/sh
if [ "$1" = --request-timeout=5s ]; then shift; fi
case "$*" in
  'config current-context') echo kind-inference-cpu-admission ;;
  'config view '*) echo https://127.0.0.1:12345 ;;
  *'exec allowed -- cat /tmp/'*) echo '{"stable":1}' ;;
esac
''')
            kubectl.chmod(0o700)
            # Network-counter collection is separate; isolate this collector's file loop.
            scripts = root / 'rehearsal'; scripts.mkdir()
            for name in ('collect_correlation.sh', 'collect_correlation_body.sh'):
                (scripts / name).write_bytes((ROOT / 'rehearsal' / name).read_bytes())
            (scripts / 'collect_network_counters.sh').write_text('#!/bin/sh\nprintf "{}\\n"\n')
            destination = root / 'capture'
            result = subprocess.run(['/bin/bash', str(scripts / 'collect_correlation.sh'),
                                     str(destination)], cwd=root,
                                    env={**os.environ, 'PATH': str(binary) + os.pathsep + os.environ['PATH']},
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ('kind-held-promotion-phases.json', 'kind-held-switchback-phases.json',
                         'kind-interrupted-stream-phases.json'):
                self.assertEqual(json.loads((destination / name).read_text()), {'stable': 1})


if __name__ == '__main__':
    unittest.main()
