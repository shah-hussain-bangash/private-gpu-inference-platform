"""Correct known answers must bracket an observed recovery; fixtures only."""

import json
import unittest

import httpx

from platform_local.recovery import observe_recovery
from rehearsal.production_review import build
import test_production_readiness as compiler_fixture


def inference(text):
    body='data: '+json.dumps(dict(type='delta',delta=text))+'\n\n'
    return httpx.Response(200,headers={'content-type':'text/event-stream'},
        text=body+'data: {"type":"completed"}\n\n')


class RecoveryCorrectnessTests(unittest.IsolatedAsyncioTestCase):
    async def drill(self,answers,*,outage=True):
        self.calls=0;self.messages=[];self.checkpoints=[];ready=0
        def handler(request):
            nonlocal ready
            if request.url.path=='/healthz':return httpx.Response(200)
            if request.url.path=='/readyz':
                ready+=1
                return httpx.Response(503 if outage and ready==2 else 200)
            self.calls+=1
            answer=answers[min(self.calls-1,len(answers)-1)]
            return inference(answer) if answer is not None else httpx.Response(503)
        async with httpx.AsyncClient(base_url='http://fixture',transport=httpx.MockTransport(handler)) as client:
            return await observe_recovery(client,label='synthetic-correctness',timeout=.06,interval=.001,
                                          announce=self.messages.append,on_checkpoint=self.checkpoints.append)

    async def test_wrong_baseline_does_not_prompt_or_signal_an_outage(self):
        result=await self.drill(['PRIVATE-WRONG'],outage=False)
        self.assertEqual(result['status'],'baseline_failed')
        self.assertEqual(self.messages,[])
        self.assertEqual(self.checkpoints,[])
        self.assertEqual(self.calls,1)

    async def test_wrong_completed_answer_is_not_recovery(self):
        result=await self.drill(['approved','PRIVATE-WRONG'])
        self.assertEqual(result['status'],'recovery_not_observed')
        self.assertIsNone(result['observed_unready_to_success_seconds'])
        self.assertFalse(result['recovery_probe_exact_match'])
        self.assertNotIn('post_outage_inference_completed',result['checkpoint_elapsed_seconds'])
        self.assertNotIn('PRIVATE',json.dumps(result))

    async def test_wrong_then_correct_waits_for_correct_answer_and_retains_attempts(self):
        result=await self.drill(['approved','PRIVATE-WRONG','approved'])
        self.assertEqual(result['status'],'recovered')
        self.assertTrue(result['recovery_probe_exact_match'])
        self.assertEqual(self.calls,3)
        self.assertEqual(result['recovery_probe_attempts'],2)
        self.assertEqual(result['recovery_probe_inexact_completions'],1)
        self.assertEqual(result['recovery_probe_outcomes'],{'completed':2})

    async def test_failed_probe_then_correct_records_every_attempt(self):
        result=await self.drill(['approved',None,'approved'])
        self.assertEqual(result['status'],'recovered')
        self.assertTrue(result['baseline_probe_exact_match'])
        self.assertEqual(result['baseline_probe_outcome'],'completed')
        self.assertEqual(result['recovery_probe_attempts'],2)
        self.assertEqual(result['recovery_probe_outcomes'],{'http_503':1,'completed':1})
        self.assertEqual(result['recovery_probe_inexact_completions'],0)


class RecoveryReviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture=compiler_fixture.EvidenceCompilerTests('test_empty_and_valid_expected_tracks')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        session,quality=self.fixture.hardware_and_quality()
        self.fixture.save('private_session',session);self.fixture.save('private_quality',quality)
        self.report=dict(declared_capture_id='f'*32,status='recovered',baseline_probe_outcome='completed',
            baseline_probe_exact_match=True,recovery_probe_outcome='completed',recovery_probe_exact_match=True,
            observed_unready_to_success_seconds=9,checkpoint_elapsed_seconds=dict(
                baseline_inference_completed=1,upstream_unready=5,upstream_ready_after_outage=12,
                post_outage_inference_completed=14))

    def status(self):
        self.fixture.save('recovery',self.report)
        return build(self.fixture.args).checks['Timed serving recovery'].status

    def test_missing_baseline_correctness_does_not_pass_review(self):
        self.report.pop('baseline_probe_exact_match')
        self.assertEqual(self.status(),'failed')

    def test_inexact_baseline_does_not_pass_review(self):
        self.report['baseline_probe_exact_match']=False
        self.assertEqual(self.status(),'failed')

    def test_noncompleted_probe_cannot_pass_with_a_truthy_exact_flag(self):
        self.report['recovery_probe_outcome']='backend_failure'
        self.assertEqual(self.status(),'failed')

    def test_complete_correct_baseline_and_recovery_pass_scoped_review(self):
        self.assertEqual(self.status(),'passed')

    def test_numeric_baseline_match_flag_is_not_a_verified_boolean(self):
        self.report['baseline_probe_exact_match']=1
        self.assertEqual(self.status(),'failed')

    def test_duplicate_baseline_keys_cannot_hide_a_failed_check(self):
        self.fixture.save('recovery',self.report)
        path=self.fixture.args.recovery
        raw=path.read_text().replace('"baseline_probe_exact_match": true',
            '"baseline_probe_exact_match":false,"baseline_probe_exact_match":true')
        path.write_text(raw)
        with self.assertRaises(ValueError):build(self.fixture.args)


if __name__=='__main__':unittest.main()
