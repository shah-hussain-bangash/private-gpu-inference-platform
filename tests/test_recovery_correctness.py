"""Correct known answers must bracket an observed recovery; fixtures only."""

import json
import unittest

import httpx

from platform_local.recovery import observe_recovery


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
