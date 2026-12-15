"""Cleanup owns one admitted request; replay must not release or refund others."""

import asyncio
from pathlib import Path
import tempfile
import unittest

from platform_local.release_store import ReleaseStore
from platform_local.workloads import SharedWorkloadLimiter, WorkloadLimiter, WorkloadPolicy


def policy():
    return WorkloadPolicy(name='fixture',subject='fixture',max_inflight=2,
                          requests_per_minute=100,max_output_tokens=16,tokens_per_day=40)


class CompletionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def limiter(self,shared=False):
        if shared:
            store=ReleaseStore(self.root/'state.sqlite','stable',{'stable':'fixture'})
            return SharedWorkloadLimiter([policy()],store,10)
        return WorkloadLimiter([policy()])

    async def admitted(self,limiter):
        workload=limiter.get('fixture')
        for request_id in ('first','second'):
            self.assertEqual(await limiter.admit(workload,request_id,reserved_tokens=20),(None,0))
        return workload

    async def test_duplicate_completion_preserves_other_inflight_request(self):
        limiter=self.limiter();workload=await self.admitted(limiter)
        await limiter.complete(workload,'first',actual_tokens=20)
        await limiter.complete(workload,'first',actual_tokens=20)
        self.assertEqual(limiter.summary()[0]['inflight'],1)

    async def test_unknown_completion_cannot_release_admitted_capacity(self):
        limiter=self.limiter();workload=await self.admitted(limiter)
        await limiter.complete(workload,'not-admitted',actual_tokens=0)
        self.assertEqual(limiter.summary()[0]['inflight'],2)
        self.assertEqual((await limiter.admit(workload,'third'))[0],'workload_concurrency_exceeded')

    async def test_completion_replay_cannot_refund_memory_charge(self):
        await self.assert_no_refund(self.limiter())

    async def test_completion_replay_cannot_refund_shared_charge(self):
        await self.assert_no_refund(self.limiter(shared=True))

    async def assert_no_refund(self,limiter):
        workload=await self.admitted(limiter)
        await limiter.complete(workload,'first',actual_tokens=20)
        await limiter.complete(workload,'first',actual_tokens=0)
        self.assertEqual(limiter.summary()[0]['tokens_last_day'],40)
        self.assertEqual(limiter.summary()[0]['inflight'],1)
        self.assertEqual((await limiter.admit(workload,'third',reserved_tokens=1))[0],
                         'workload_token_budget_exceeded')

    async def test_duplicate_memory_admission_is_refused_without_new_slot(self):
        limiter=self.limiter();workload=limiter.get('fixture')
        await limiter.admit(workload,'same',reserved_tokens=20)
        with self.assertRaises(ValueError):
            await limiter.admit(workload,'same',reserved_tokens=0)
        self.assertEqual(limiter.summary()[0]['inflight'],1)

    async def test_missing_usage_first_completion_cannot_be_refunded_later(self):
        for shared in (False,True):
            limiter=self.limiter(shared);workload=await self.admitted(limiter)
            await limiter.complete(workload,'first')
            await limiter.complete(workload,'first',actual_tokens=0)
            self.assertEqual(limiter.summary()[0]['tokens_last_day'],40)

    async def test_shared_completion_replay_from_another_limiter_keeps_first_charge(self):
        first=self.limiter(True);workload=await self.admitted(first)
        peer=SharedWorkloadLimiter([policy()],first.store,10)
        await first.complete(workload,'first',actual_tokens=20)
        await asyncio.gather(*(peer.complete(peer.get('fixture'),'first',actual_tokens=0) for _ in range(8)))
        self.assertEqual(peer.summary()[0]['tokens_last_day'],40)
        self.assertEqual(peer.summary()[0]['inflight'],1)

    async def test_invalid_first_completion_keeps_reservation_on_replay(self):
        for shared in (False,True):
            limiter=self.limiter(shared);workload=await self.admitted(limiter)
            with self.assertRaises(ValueError):
                await limiter.complete(workload,'first',actual_tokens=-1)
            await limiter.complete(workload,'first',actual_tokens=0)
            self.assertEqual(limiter.summary()[0]['tokens_last_day'],40)
            self.assertEqual(limiter.summary()[0]['inflight'],1)

    async def test_valid_reconciliation_and_full_cleanup_are_preserved(self):
        for shared in (False,True):
            limiter=self.limiter(shared);workload=await self.admitted(limiter)
            await limiter.complete(workload,'first',actual_tokens=12)
            await limiter.complete(workload,'second',actual_tokens=15)
            self.assertEqual(limiter.summary()[0]['tokens_last_day'],27)
            self.assertEqual(limiter.summary()[0]['inflight'],0)


if __name__=='__main__':
    unittest.main()
