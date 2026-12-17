"""Exercise the real shell observer and collector without a cluster or network."""

import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from rehearsal.trace_gateway import PREFIX


ROOT = Path(__file__).resolve().parents[1]
FAKE_KUBECTL = '''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args[:1] == ['--request-timeout=5s']: args = args[1:]
if args[:2] == ['config','current-context']:
    print('unowned-context' if os.environ.get('BAD_CONTEXT') == '1' else 'kind-inference-cpu-admission')
elif args[:2] == ['config','view']:
    print('https://127.0.0.1:12345')
elif 'exec' in args:
    if 'cat' in args:
        sys.exit(1)  # The isolated sampler has not started in this phase.
    print(json.dumps({'synthetic_evaluator':True}))
    sys.exit(int(os.environ['EVALUATOR_EXIT']))
elif 'logs' in args:
    print('PRIVATE-RAW-LOG')
    print(os.environ['SYNTHETIC_TRACE'])
elif 'get' in args and 'pods' in args:
    print('pod/owned-candidate' if args[-1] == 'name' else 'owned-candidate\\tuid-before-rollback\\tnode')
else:
    sys.exit(2)
'''


class ArchivedConnectionFailureTests(unittest.TestCase):
    def test_retained_candidate_has_caller_id_and_connection_timeout(self):
        archive = ROOT/'evidence/kubernetes-pre-isolation-failure-48499308922.zip'
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
            'e45fb7b3ad17d8be8603cca0a632b64d9517b312b19378ab19de4e3b16745f73')
        with zipfile.ZipFile(archive) as zipped:
            report = json.loads(zipped.read('release-candidate.json'))
            case = next(row for row in report['report']['cases'] if row['id'] == 'holdout-source-04-en')
            self.assertEqual(case['outcome'],'client_timeout')
            diagnostic = case['diagnostic']
            self.assertEqual(diagnostic['probe_id'],'cb36cd3a95b3428fadf31033a436862d')
            self.assertNotIn('request_id',diagnostic)
            self.assertEqual([row['event'] for row in diagnostic['events']],
                ['connection.connect_tcp.started','connection.connect_tcp.failed'])
            self.assertEqual(diagnostic['events'][-1]['exception_type'],'ConnectTimeout')
            self.assertEqual(diagnostic['events'][-1]['elapsed_ms'],5004.8778)
            rows = [row for name in zipped.namelist() if name.startswith('correlation-final/trace-')
                    for row in json.loads(zipped.read(name))['records']]
            self.assertEqual(len(rows),504)
            self.assertFalse(any(row['probe_id'] == diagnostic['probe_id'] for row in rows))
            self.assertEqual(report['gate']['decision'],'block')


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'requires local POSIX shell')
class ReplacementCaptureTests(unittest.TestCase):
    def test_snapshot_retains_current_pod_and_preserves_evaluator_status(self):
        script = (ROOT/'rehearsal/kind_network.sh').read_text()
        observer = 'observe_release() {' + script.split('observe_release() {',1)[1].split('\nread_decision()',1)[0]
        row = dict(probe_id='c'*32, component='gateway',event='request.received',
                   monotonic_seconds=1,elapsed_ms=0,raw_payload='PRIVATE-PAYLOAD')
        for evaluator_exit, bad_context, scenario in [(0,False,'pod-loss'),(13,False,'pod-loss'),
                (13,True,'pod-loss'),(0,True,'pod-loss'),(0,False,'worker-loss')]:
            with self.subTest(exit=evaluator_exit,bad_context=bad_context,scenario=scenario), tempfile.TemporaryDirectory() as folder:
                temp = Path(folder)
                kubectl = temp/'kubectl'
                kubectl.write_text(FAKE_KUBECTL)
                kubectl.chmod(0o700)
                evidence = temp/'evidence'
                evidence.mkdir()
                env = dict(os.environ, PATH=str(temp)+os.pathsep+str(Path(sys.executable).parent)+os.pathsep+os.environ['PATH'],
                    EVALUATOR_EXIT=str(evaluator_exit), BAD_CONTEXT='1' if bad_context else '0',
                    SYNTHETIC_TRACE=PREFIX+json.dumps(row), GITHUB_SHA='a'*40,
                    release_dir=str(evidence),service_ip='127.0.0.1',scenario=scenario)
                command = observer + '\nif observe_release candidate; then result=0; else result=$?; fi\nprintf "observer_status=%s\\n" "$result"\n'
                result = subprocess.run(['bash','-euo','pipefail','-c',command],cwd=ROOT,env=env,
                                        capture_output=True,text=True,timeout=20)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertIn(f'observer_status={evaluator_exit}',result.stdout)
                self.assertTrue(json.loads((evidence/'release-candidate.json').read_text())['synthetic_evaluator'])
                snapshot = evidence/'replacement-candidate-correlation'
                if bad_context or scenario == 'worker-loss':
                    self.assertFalse(snapshot.exists())
                    continue
                self.assertIn('uid-before-rollback',(snapshot/'pods.tsv').read_text())
                traces = list(snapshot.glob('trace-*.json'))
                self.assertEqual(len(traces),2)
                for trace in traces:
                    content = trace.read_text()
                    self.assertNotIn('PRIVATE-',content)
                    report = json.loads(content)
                    self.assertEqual(report['records'][0]['probe_id'],'c'*32)
                    self.assertEqual(report['rejected_or_overflow_rows'],0)
