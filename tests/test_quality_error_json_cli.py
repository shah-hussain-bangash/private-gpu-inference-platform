"""Archived exposed/synthetic JSON only; no model calls or held-out review."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ErrorJsonCliTests(unittest.TestCase):
    def command(self,path):
        return subprocess.run([sys.executable,'-m','rehearsal.quality_errors',str(path)],
                              cwd=ROOT,capture_output=True,text=True,timeout=30)

    def test_valid_archived_diagnostic_keeps_results_and_no_release_authority(self):
        result = self.command(ROOT/'evidence/quality-serving-recovery.json')
        self.assertEqual(result.returncode,0,result.stderr)
        expected = json.loads((ROOT/'evidence/bilingual-error-analysis.json').read_bytes())
        self.assertEqual(json.loads(result.stdout),expected)
        self.assertEqual(expected['release_authorization'],'Not provided by this diagnostic.')

    def test_ambiguous_or_nonfinite_json_is_not_a_successful_diagnostic(self):
        original = (ROOT/'evidence/quality-serving-recovery.json').read_text(encoding='utf-8')
        variants = {
            'duplicate_source':'{"source_unchanged":false,'+original.lstrip()[1:],
            'nested_duplicate':'{"extra":{"PRIVATE":false,"PRIVATE":true},'+original.lstrip()[1:],
            **{number:'{"extra":'+number+','+original.lstrip()[1:]
               for number in ('NaN','Infinity','-Infinity','1e999')}
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'synthetic.json'
            for name,raw in variants.items():
                path.write_text(raw,encoding='utf-8')
                result = self.command(path)
                with self.subTest(variant=name):
                    self.assertEqual(result.returncode,2)
                    self.assertEqual(result.stdout,'')
                    self.assertNotIn('PRIVATE',result.stderr)

    def test_missing_input_does_not_disclose_private_path(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.command(Path(directory)/'PRIVATE-credential-location.json')
        self.assertEqual(result.returncode,2)
        self.assertEqual(result.stdout,'')
        self.assertNotIn('PRIVATE',result.stderr)
        self.assertNotIn(directory,result.stderr)


if __name__ == '__main__':
    unittest.main()
