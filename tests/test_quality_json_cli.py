"""Retained exposed/failed reports and synthetic malformed JSON; no inference."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class QualityJsonCliTests(unittest.TestCase):
    def inputs(self):
        failed = json.loads((ROOT/'evidence/workstation-attempt-02-report-2026-12-11.json').read_bytes())
        archive = json.loads((ROOT/'evidence/quality-serving-recovery.json').read_bytes())
        # Exposed trace relabelled only inside this disposable parser fixture.
        run = next(row for row in archive['runs'] if row['dataset'] == 'synthetic-procurement-bilingual-workstation-challenge-v1'
                   and any(t['matched'] < t['attempted'] for t in row['by_language'].values()))
        run['declared_environment'] = 'protocol-fixture'
        return (
            ('rehearsal.quality_decision', failed, []),
            ('rehearsal.release_gate', run, ['--dataset','bilingual-workstation-challenge-v1','--revision',run['git_revision'],
             '--environment','protocol-fixture','--max-output-tokens','16',
             '--minimum-english','1','--minimum-arabic','1'])
        )

    def command(self, module, path, options):
        return subprocess.run([sys.executable,'-m',module,str(path),*options], cwd=ROOT,
                              capture_output=True, text=True, timeout=30)

    def test_valid_blocked_evidence_stays_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'report.json'
            for module,document,options in self.inputs():
                path.write_text(json.dumps(document), encoding='utf-8')
                result = self.command(module,path,options)
                with self.subTest(module=module):
                    self.assertEqual(result.returncode,1,result.stderr)
                    self.assertEqual(json.loads(result.stdout)['decision'],'block')

    def test_ambiguous_or_nonfinite_input_cannot_be_compiled(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'report.json'
            for module,document,options in self.inputs():
                encoded = json.dumps(document)
                key = 'source_unchanged' if module.endswith('quality_decision') else 'declared_environment'
                variants = {
                    'duplicate_gate_field':'{"'+key+'":"PRIVATE-first-value",'+encoded[1:],
                    'duplicate_nested_field':'{"extra":{"PRIVATE":false,"PRIVATE":true},'+encoded[1:],
                    **{number:'{"extra":'+number+','+encoded[1:]
                       for number in ('NaN','Infinity','-Infinity','1e999')}
                }
                for name,raw in variants.items():
                    path.write_text(raw,encoding='utf-8')
                    result = self.command(module,path,options)
                    with self.subTest(module=module,variant=name):
                        self.assertEqual(result.returncode,2)
                        self.assertEqual(result.stdout,'')
                        self.assertNotIn('PRIVATE',result.stderr)

    def test_input_errors_do_not_export_private_path(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory)/'PRIVATE-credential-location.json'
            for module,_,options in self.inputs():
                result = self.command(module,missing,options)
                with self.subTest(module=module):
                    self.assertEqual(result.returncode,2)
                    self.assertEqual(result.stdout,'')
                    self.assertNotIn('PRIVATE',result.stderr)
                    self.assertNotIn(directory,result.stderr)


if __name__ == '__main__':
    unittest.main()
