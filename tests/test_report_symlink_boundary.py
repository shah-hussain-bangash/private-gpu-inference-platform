"""POSIX temporary symlink fixtures only; no model, credentials or live report paths."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.report_store import checked_output, write_report
from rehearsal.workstation_final import checked_output as final_output


@unittest.skipUnless(os.name == 'posix','Requires POSIX temporary symlink fixtures.')
class ReportSymlinkBoundaryTests(unittest.TestCase):
    def check(self, kind, output, source):
        if kind == 'shared':
            return checked_output(output,source)
        with patch('rehearsal.workstation_final.SOURCE_ROOT',source):
            return final_output(output)

    def test_in_checkout_leaf_alias_cannot_be_replaced_with_a_report(self):
        for kind in ('shared','final'):
            with self.subTest(checker=kind), tempfile.TemporaryDirectory() as directory:
                source = Path(directory)/'source'
                source.mkdir()
                target = Path(directory)/'external.json'
                target.write_bytes(b'preserved external fixture')
                alias = source/'report.json'
                alias.symlink_to(target)
                rejected = False
                try:
                    destination = self.check(kind,alias,source)
                except ValueError:
                    rejected = True
                else:
                    # On pre-fix code, real os.replace replaces the symlink inside
                    # this disposable source folder, not the external target.
                    write_report(destination,{'decision':'block','fixture':'PRIVATE synthetic'})
                self.assertTrue(rejected,'Checker allowed a report to replace an in-checkout leaf alias.')
                self.assertTrue(alias.is_symlink())
                self.assertEqual(target.read_bytes(),b'preserved external fixture')
                self.assertEqual(list(source.iterdir()),[alias])

    def test_dangling_in_checkout_leaf_alias_is_also_refused(self):
        for kind in ('shared','final'):
            with self.subTest(checker=kind), tempfile.TemporaryDirectory() as directory:
                source = Path(directory)/'source'
                source.mkdir()
                target = Path(directory)/'absent.json'
                alias = source/'report.json'
                alias.symlink_to(target)
                with self.assertRaises(ValueError):
                    self.check(kind,alias,source)
                self.assertTrue(alias.is_symlink())
                self.assertFalse(target.exists())

    def test_parent_alias_to_external_storage_keeps_actual_report_external(self):
        for kind in ('shared','final'):
            with self.subTest(checker=kind), tempfile.TemporaryDirectory() as directory:
                source,external = Path(directory)/'source',Path(directory)/'external'
                source.mkdir()
                external.mkdir()
                parent_alias = source/'external-reports'
                parent_alias.symlink_to(external,target_is_directory=True)
                destination = self.check(kind,parent_alias/'report.json',source)
                write_report(destination,{'decision':'block','fixture':'temporary'})
                self.assertEqual(json.loads((external/'report.json').read_bytes())['decision'],'block')
                self.assertTrue(parent_alias.is_symlink())
                self.assertEqual(list(source.iterdir()),[parent_alias])

    def test_external_leaf_alias_into_checkout_stays_refused(self):
        for kind in ('shared','final'):
            with self.subTest(checker=kind), tempfile.TemporaryDirectory() as directory:
                source = Path(directory)/'source'
                source.mkdir()
                target = source/'frozen.json'
                target.write_bytes(b'preserved synthetic source')
                alias = Path(directory)/'external-alias.json'
                alias.symlink_to(target)
                with self.assertRaises(ValueError):
                    self.check(kind,alias,source)
                self.assertTrue(alias.is_symlink())
                self.assertEqual(target.read_bytes(),b'preserved synthetic source')


if __name__ == '__main__':
    unittest.main()
