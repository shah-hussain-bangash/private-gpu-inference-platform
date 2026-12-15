"""Quota reconciliation must not trust malformed or contradictory usage reports."""
from pathlib import Path
import tempfile
import unittest

import httpx

from platform_local.gateway import create_app
from platform_local.release_store import ReleaseStore
from platform_local.workloads import WorkloadLimiter, SharedWorkloadLimiter
from platform_local.usage_integrity import token_count, validated_usage
import test_inference_capabilities as fixtures


class UsageBackend:
    def __init__(self, usage): self.usage=usage; self.calls=0
    async def count_prompt_tokens(self, request): return 10
    async def __call__(self, request):
        self.calls+=1
        yield "synthetic"
        request._usage=dict(self.usage) if self.usage is not None else None


class UsageIntegrityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def limiter(self, shared=False, budget=14):
        policy=fixtures.policy(tokens_per_day=budget)
        if shared:
            store=ReleaseStore(self.root/'state.sqlite','stable',{'stable':'fixture'})
            return SharedWorkloadLimiter([policy],store,10)
        return WorkloadLimiter([policy])

    async def run_gateway(self, limiter, usage):
        backend=UsageBackend(usage)
        app=create_app(backend=backend,authenticate=fixtures.enrolled,workloads=limiter,public_model='documents')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture') as client:
            responses=[await client.post('/v1/chat/completions',headers=fixtures.HEADERS,
                json={**fixtures.PAYLOAD,'max_tokens':4}) for _ in range(2)]
        return responses,backend

    async def test_zero_report_cannot_refund_counted_prompt_in_memory(self):
        limiter=self.limiter()
        responses,backend=await self.run_gateway(limiter,{'prompt_tokens':0,'completion_tokens':0,'total_tokens':0})
        self.assertEqual([row.status_code for row in responses],[502,429])
        self.assertEqual(backend.calls,1)
        self.assertEqual(limiter.summary()[0]['tokens_last_day'],14)

    async def test_zero_report_cannot_refund_counted_prompt_in_shared_sqlite(self):
        limiter=self.limiter(shared=True)
        responses,backend=await self.run_gateway(limiter,{'prompt_tokens':0,'completion_tokens':0,'total_tokens':0})
        self.assertEqual([row.status_code for row in responses],[502,429])
        self.assertEqual(backend.calls,1)
        self.assertEqual(limiter.summary()[0]['tokens_last_day'],14)

    async def test_negative_generic_usage_is_not_a_completed_response(self):
        responses,_=await self.run_gateway(self.limiter(),{'prompt_tokens':10,'completion_tokens':-12,'total_tokens':-2})
        self.assertEqual(responses[0].status_code,502)

    async def test_invalid_completion_total_does_not_corrupt_in_memory_balance(self):
        limiter=self.limiter();workload=limiter.get('app')
        self.assertEqual(await limiter.admit(workload,'one',reserved_tokens=14),(None,0))
        with self.assertRaises(ValueError): await limiter.complete(workload,'one',actual_tokens=-1)
        self.assertEqual(limiter.summary()[0]['tokens_last_day'],14)
        self.assertEqual(limiter.summary()[0]['inflight'],0)

    async def test_invalid_completion_total_does_not_corrupt_shared_balance(self):
        limiter=self.limiter(shared=True);workload=limiter.get('app')
        self.assertEqual(await limiter.admit(workload,'one',reserved_tokens=14),(None,0))
        with self.assertRaises(ValueError): await limiter.complete(workload,'one',actual_tokens=-1)
        self.assertEqual(limiter.summary()[0]['tokens_last_day'],14)
        self.assertEqual(limiter.summary()[0]['inflight'],0)

    async def test_invalid_reservation_is_refused_without_admission(self):
        for shared in (False,True):
            limiter=self.limiter(shared=shared);workload=limiter.get('app')
            with self.assertRaises(ValueError): await limiter.admit(workload,'invalid',reserved_tokens=-1)
            self.assertEqual(limiter.summary()[0]['inflight'],0)

    async def test_valid_usage_reconciles_and_releases_capacity(self):
        for shared in (False, True):
            limiter=self.limiter(shared=shared, budget=100)
            responses,backend=await self.run_gateway(limiter,dict(prompt_tokens=10,completion_tokens=2,total_tokens=12))
            self.assertEqual([r.status_code for r in responses],[200,200])
            self.assertEqual(backend.calls,2)
            self.assertEqual(limiter.summary()[0]['tokens_last_day'],24)
            self.assertEqual(limiter.summary()[0]['inflight'],0)

    async def test_missing_usage_keeps_reservation(self):
        for shared in (False, True):
            limiter=self.limiter(shared=shared)
            responses,_=await self.run_gateway(limiter,None)
            self.assertEqual([r.status_code for r in responses],[200,429])
            self.assertIsNone(responses[0].json()['usage'])
            self.assertEqual(limiter.summary()[0]['tokens_last_day'],14)

    async def test_stream_failure_has_no_success_terminal_and_releases_capacity(self):
        for standard in (False, True):
            limiter=self.limiter(budget=100)
            backend=UsageBackend(dict(prompt_tokens=0,completion_tokens=0,total_tokens=0))
            app=create_app(backend=backend,authenticate=fixtures.enrolled,workloads=limiter,public_model='documents')
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture') as client:
                for _ in range(3):
                    response=await client.post('/v1/chat/completions',headers={**fixtures.HEADERS,**({'X-Inference-Protocol':'openai'} if standard else {})},json={**fixtures.PAYLOAD,'max_tokens':4,'stream':True})
                    self.assertIn('backend_failure',response.text)
                    self.assertNotIn('[DONE]',response.text)
                    self.assertNotIn('"finish_reason": "stop"',response.text)
            self.assertEqual(backend.calls,3)
            self.assertEqual(limiter.summary()[0]['inflight'],0)

    def test_usage_shape_and_counts(self):
        valid=dict(prompt_tokens=10,completion_tokens=2,total_tokens=12)
        self.assertEqual(validated_usage(valid,10),valid)
        self.assertIsNone(validated_usage(None,10))
        for bad in (True,-1,1.5,'1',2**63,None):
            with self.subTest(count=repr(bad)),self.assertRaises(ValueError): token_count(bad)
        for bad in ([],{},valid|{'total_tokens':13},valid|{'prompt_tokens':True},
                    valid|{'completion_tokens':-1},valid|{'total_tokens':2**63}):
            with self.subTest(usage=repr(bad)),self.assertRaises(ValueError): validated_usage(bad,10)
        with self.assertRaises(ValueError): validated_usage(valid,9)


if __name__=='__main__': unittest.main()
