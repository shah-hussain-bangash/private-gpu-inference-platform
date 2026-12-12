from contextlib import redirect_stdout
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest

from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.release_gate import assess
from rehearsal.replacement_audit import STAGES, audit, main


class ReplacementAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        dataset, digest, frozen = load_dataset(DATASETS['bilingual-holdout-v1'])
        self.reports, self.traces = {}, {}
        for n, stage in enumerate(STAGES):
            folder = self.root/f'replacement-{stage}-correlation'
            folder.mkdir()
            pod, uid = f'fixture-{stage}',f'0000000{n}-0000-0000-0000-000000000000'
            (folder/'pods.tsv').write_text(f'{pod}\t{uid}\tnode\n')
            cases, gateway, upstream = [], [], []
            for i, original in enumerate(frozen):
                pid, rid = f'{n*100+i:032x}',f'{n*100+i+1000:032x}'
                cases.append(dict(id=original['id'],language=original['language'],category=original['category'],
                    outcome='completed',exact_match=not(stage == 'candidate' and original['id'] == 'holdout-source-01-ar'),
                    diagnostic=dict(probe_id=pid,request_id=rid,status=200)))
                base = dict(probe_id=pid,elapsed_ms=1,monotonic_seconds=1)
                gateway.extend([dict(base,component='gateway',event='request.received'),
                    dict(base,component='gateway',event='gateway.observation',request_id=rid,outcome='completed')])
                upstream.append(dict(base,component='upstream',event='request.received'))
            tallies = {language:dict(attempted=12,completed=12,matched=11 if stage == 'candidate' and language == 'ar' else 12)
                       for language in ('en','ar')}
            report = dict(schema_version=1,label=stage,git_revision='a'*40,declared_environment='protocol-fixture',
                dataset=dataset,dataset_sha256=digest,max_output_tokens=16,cases=cases,by_language=tallies)
            gate = assess(report,dataset_path=DATASETS['bilingual-holdout-v1'],revision='a'*40,
                environment='protocol-fixture',max_output_tokens=16,minima={'en':'1','ar':'1'})
            self.reports[stage] = dict(stage=stage,unauthenticated_http_status=401,report=report,gate=gate)
            self.traces[stage] = {'gateway':dict(schema_version=1,records=gateway,rejected_or_overflow_rows=0),
                                 'vllm':dict(schema_version=1,records=upstream,rejected_or_overflow_rows=0)}
        self.write()

    def write(self):
        for stage in STAGES:
            (self.root/f'release-{stage}.json').write_text(json.dumps(self.reports[stage]))
            for container,trace in self.traces[stage].items():
                (self.root/f'replacement-{stage}-correlation/trace-fixture-{stage}-{container}.json').write_text(json.dumps(trace))

    def test_complete_fixture_and_cli(self):
        result = audit(self.root)
        self.assertTrue(result['passed'])
        self.assertEqual([row['joined_requests'] for row in result['stages'].values()],[24,24,24])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]),0)

    def test_missing_and_duplicate_receipts_fail(self):
        self.traces['candidate']['vllm']['records'].pop()
        self.traces['stable']['gateway']['records'].append(copy.deepcopy(self.traces['stable']['gateway']['records'][0]))
        self.write()
        result = audit(self.root)
        for stage in ('stable','candidate'):
            self.assertFalse(result['stages'][stage]['checks']['all_requests_join_same_pod_receipts_and_outcomes'])

    def test_stored_decision_and_auth_cannot_be_forged(self):
        self.reports['candidate']['gate']['decision'] = 'allow'
        self.reports['stable']['unauthenticated_http_status'] = 200
        self.write()
        result = audit(self.root)
        self.assertFalse(result['stages']['candidate']['checks']['stored_gate_matches_recomputed'])
        self.assertFalse(result['stages']['stable']['checks']['anonymous_request_denied'])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]),1)

    def test_reused_pod_uid_cannot_prove_replacement(self):
        candidate = self.root/'replacement-candidate-correlation/pods.tsv'
        candidate.write_text('fixture-candidate\t00000000-0000-0000-0000-000000000000\tnode\n')
        self.assertFalse(audit(self.root)['checks']['distinct_serving_pod_per_stage'])

    def test_truncated_or_wrong_container_traces_fail(self):
        self.traces['stable']['gateway']['rejected_or_overflow_rows'] = 1
        self.traces['rollback']['vllm']['records'][0]['component'] = 'gateway'
        self.write()
        result = audit(self.root)
        self.assertFalse(result['stages']['stable']['checks']['trace_export_complete'])
        self.assertFalse(result['stages']['rollback']['checks']['trace_components_match_container'])

    def test_mixed_revision_and_cross_stage_replay_fail(self):
        candidate = self.reports['candidate']['report']
        candidate['git_revision'] = 'b'*40
        self.reports['candidate']['gate'] = assess(candidate,dataset_path=DATASETS['bilingual-holdout-v1'],revision='b'*40,
            environment='protocol-fixture',max_output_tokens=16,minima={'en':'1','ar':'1'})
        old = candidate['cases'][0]['diagnostic']['probe_id']
        replay = self.reports['stable']['report']['cases'][0]['diagnostic']['probe_id']
        candidate['cases'][0]['diagnostic']['probe_id'] = replay
        for trace in self.traces['candidate'].values():
            for row in trace['records']:
                if row['probe_id'] == old:
                    row['probe_id'] = replay
        self.write()
        result = audit(self.root)
        self.assertTrue(result['stages']['candidate']['passed'])
        self.assertFalse(result['checks']['same_tested_revision'])
        self.assertFalse(result['checks']['unique_probe_ids_across_stages'])

    def test_case_inventory_or_trace_identity_invalid_input_is_sanitised(self):
        self.reports['candidate']['report']['cases'][0]['id'] = 'PRIVATE-INVALID-ID'
        self.write()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main([str(self.root)]),2)
        self.assertNotIn('PRIVATE',output.getvalue())
        self.assertNotIn(str(self.root),output.getvalue())
        self.reports['candidate']['report']['cases'][0]['id'] = load_dataset(DATASETS['bilingual-holdout-v1'])[2][0]['id']
        self.write()
        (self.root/'replacement-stable-correlation/trace-unrecorded-gateway.json').write_text('{}')
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]),2)
