import contextlib
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from platform_local.production_evidence import TABLES
from rehearsal import shared_recovery as recovery


def fixture_manifest():
    return {'tables': {name:{'rows':1,'sha256':'a'*64} for name in (*TABLES,'workload_budget_overrides')},
            'sequences':{'fixture_seq':{'sha256':'b'*64}},
            'release_state':{'generation':7,'active':'candidate','previous':'stable'},'server_version_num':160000}


class SharedRecoveryTests(unittest.TestCase):
    def execute(self, destination, *, before=None, restored=None, after=None, same=False, occupied=0, failed_command=None):
        before=before or fixture_manifest(); restored=restored or deepcopy(before); after=after or deepcopy(before)
        calls=[]
        def command(tool,args,service,**kwargs):
            calls.append((tool,service))
            if tool==failed_command:
                raise subprocess.CalledProcessError(1,[tool],stderr=b'PRIVATE-DIAGNOSTIC-MUST-NOT-LEAK')
            if tool=='pg_dump': Path(args[-1]).write_bytes(b'unit fixture dump only')
            return b''
        with patch.object(recovery,'database_identity',side_effect=lambda service:b'same' if same else service.encode()), \
             patch.object(recovery,'target_object_count',return_value=occupied), \
             patch.object(recovery,'content_manifest',side_effect=[before,restored,after]), \
             patch.object(recovery,'command',side_effect=command):
            result=recovery.verify('source','target',destination)
        return result,calls

    @unittest.skipUnless(os.name=='posix','Archive durability requires POSIX directory fsync.')
    def test_verified_archive_requires_all_content_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            destination=Path(folder)/'archive.dump'
            report,calls=self.execute(destination)
            self.assertEqual(report['status'],'verified')
            self.assertTrue(all(report['checks'].values()))
            self.assertEqual(calls,[('pg_dump','source'),('pg_restore','target')])
            self.assertEqual(destination.read_bytes(),b'unit fixture dump only')
            self.assertEqual(destination.stat().st_mode & 0o777,0o600)
            self.assertEqual(report['archive_sha256'],hashlib.sha256(destination.read_bytes()).hexdigest())
            self.assertEqual(report['source_manifest_sha256'],report['restored_manifest_sha256'])
            self.assertGreaterEqual(report['restore_seconds'],0)

    def test_same_database_nonempty_target_and_existing_archive_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            destination=Path(folder)/'archive.dump'
            for kwargs,code in [({'same':True},'same_database'),({'occupied':1},'target_not_empty')]:
                with self.subTest(code=code),self.assertRaises(recovery.RestoreVerificationFailed) as caught:
                    self.execute(destination,**kwargs)
                self.assertEqual(caught.exception.report['failure_code'],code)
                self.assertFalse(caught.exception.report['checks']['restore_completed'])
                self.assertFalse(destination.exists())
            destination.write_bytes(b'keep existing archive')
            with self.assertRaises(recovery.RestoreVerificationFailed) as caught:
                self.execute(destination)
            self.assertEqual(caught.exception.report['failure_code'],'destination_exists')
            self.assertEqual(destination.read_bytes(),b'keep existing archive')

    def test_equal_counts_with_changed_values_or_sequence_are_rejected(self):
        for field in ['row','sequence']:
            with tempfile.TemporaryDirectory() as folder:
                corrupted=fixture_manifest()
                if field=='row': corrupted['tables']['workload_budget_overrides']['sha256']='c'*64
                else: corrupted['sequences']['fixture_seq']['sha256']='c'*64
                destination=Path(folder)/'archive.dump'
                with self.assertRaises(recovery.RestoreVerificationFailed) as caught:
                    self.execute(destination,restored=corrupted)
                report=caught.exception.report
                self.assertEqual(report['failure_code'],'content_mismatch')
                self.assertEqual(report['failed_phase'],'content_verification')
                self.assertTrue(report['checks']['restore_completed'])
                self.assertFalse(report['checks']['content_verified'])
                self.assertFalse(report['checks']['archive_published'])
                self.assertFalse(destination.exists())

    def test_source_changes_and_restore_errors_are_reported_without_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            changed=fixture_manifest(); changed['tables']['release_events']['rows']=2
            with self.assertRaises(recovery.RestoreVerificationFailed) as caught:
                self.execute(Path(folder)/'archive.dump',after=changed)
            self.assertEqual(caught.exception.report['failure_code'],'source_changed')
            self.assertTrue(caught.exception.report['checks']['restore_completed'])
            with self.assertRaises(recovery.RestoreVerificationFailed) as caught:
                self.execute(Path(folder)/'archive.dump',failed_command='pg_restore')
            report=caught.exception.report
            self.assertEqual(report['failed_phase'],'restore')
            self.assertFalse(report['checks']['restore_completed'])
            self.assertNotIn('PRIVATE-DIAGNOSTIC',json.dumps(report))

    def test_manifest_covers_all_tables_and_rejects_truncation(self):
        rows=[{'kind':'catalog','version':160000,'relation_count':len(TABLES)+1,'unsupported':0},
              *[{'kind':'table','name':name,'rows':['a'*64]} for name in TABLES],
              {'kind':'sequence','name':'fixture_seq','state':[3,True]},
              {'kind':'release','state':{'generation':7,'active':'candidate','previous':'stable'}}]
        encode=lambda value:'\n'.join(json.dumps(r) for r in value).encode()
        manifest=recovery.parse_manifest(encode(rows),1)
        self.assertEqual(set(manifest['tables']),set(TABLES))
        self.assertEqual(len(manifest['sequences']),1)
        invalid=deepcopy(rows);invalid[1]['rows']=['a'*64,'b'*64]
        with self.assertRaisesRegex(recovery.CheckFailed,'row_limit'): recovery.parse_manifest(encode(invalid),1)
        invalid=deepcopy(rows);invalid[0]['unsupported']=1
        with self.assertRaisesRegex(recovery.CheckFailed,'unsupported'): recovery.parse_manifest(encode(invalid),1)
        with self.assertRaises(recovery.CheckFailed): recovery.parse_manifest(encode(rows[:-1]),1)
        self.assertIn('REPEATABLE READ READ ONLY',recovery.manifest_script(1))
        self.assertIn('LIMIT 2',recovery.manifest_script(1))
        for bound in [0,10001,True]:
            with self.assertRaises(ValueError): recovery.manifest_script(bound)

    def test_commands_use_named_services_and_do_not_inherit_other_pg_settings(self):
        with patch.dict(os.environ,{'PGSERVICEFILE':'/restricted/fixture-services','PGPASSWORD':'do-not-inherit',
                                    'PGHOST':'unrelated','PATH':'fixture'},clear=True), \
             patch.object(recovery.subprocess,'run',return_value=SimpleNamespace(stdout=b'ok')) as run:
            self.assertEqual(recovery.command('psql',['-X'],'source',input_text='SELECT 1;'),b'ok')
        self.assertEqual(run.call_args.kwargs['env'],{'PGSERVICEFILE':'/restricted/fixture-services','PATH':'fixture'})
        self.assertEqual(run.call_args.kwargs['input'],b'SELECT 1;')
        self.assertIn('sslmode=verify-full',run.call_args.args[0][1])
        with self.assertRaises(ValueError): recovery.connection('bad service;')

    def test_failure_cli_emits_structured_phase_and_nonzero_status(self):
        report={'status':'failed','failed_phase':'restore','checks':{'restore_completed':False}}
        with patch('sys.argv',['shared_recovery','--source-service','source','--restore-service','target',
                               '--destination','unused']), \
             patch.object(recovery,'verify',side_effect=recovery.RestoreVerificationFailed(report)), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(recovery.main(),2)
        self.assertEqual(json.loads(output.getvalue()),report)
