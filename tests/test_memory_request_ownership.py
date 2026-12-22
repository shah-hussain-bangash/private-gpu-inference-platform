"""Memory admission cleanup owns one active request, using synthetic IDs only."""

import asyncio
import unittest

from platform_local.workloads import WorkloadLimiter, WorkloadPolicy


def policy(name="fixture", *, capacity=2, rate=30):
    return WorkloadPolicy(name=name, subject=name, max_inflight=capacity,
                          requests_per_minute=rate, max_output_tokens=16)


def row(limiter, name="fixture"):
    return next(item for item in limiter.summary() if item["name"] == name)


class MemoryRequestOwnershipTests(unittest.IsolatedAsyncioTestCase):
    async def test_replayed_completion_preserves_another_active_request(self):
        limiter = WorkloadLimiter([policy()])
        workload = limiter.get("fixture")
        for request_id in ("first", "second"):
            self.assertEqual(await limiter.admit(workload, request_id), (None, 0))
        await asyncio.gather(*(limiter.complete(workload, "first") for _ in range(8)))
        self.assertEqual(row(limiter)["inflight"], 1)
        self.assertEqual(await limiter.admit(workload, "third"), (None, 0))
        self.assertEqual((await limiter.admit(workload, "fourth"))[0],
                         "workload_concurrency_exceeded")
        await limiter.complete(workload, "second")
        await limiter.complete(workload, "third")
        self.assertEqual(row(limiter)["inflight"], 0)
        self.assertEqual(row(limiter)["admitted_last_minute"], 3)

    async def test_unknown_or_wrong_workload_completion_does_not_release_capacity(self):
        limiter = WorkloadLimiter([policy(capacity=1), policy("peer", capacity=1)])
        owner, peer = limiter.get("fixture"), limiter.get("peer")
        self.assertEqual(await limiter.admit(owner, "owned"), (None, 0))
        await limiter.complete(peer, "owned")
        self.assertEqual(row(limiter, "peer")["inflight"], 0)
        await limiter.complete(owner, "unknown")
        self.assertEqual(row(limiter)["inflight"], 1)
        self.assertEqual((await limiter.admit(owner, "next"))[0],
                         "workload_concurrency_exceeded")
        await limiter.complete(owner, "owned")
        self.assertEqual(row(limiter)["inflight"], 0)

    async def test_duplicate_active_admission_is_refused_without_another_charge(self):
        limiter = WorkloadLimiter([policy()])
        workload = limiter.get("fixture")
        results = await asyncio.gather(limiter.admit(workload, "same"),
                                       limiter.admit(workload, "same"),
                                       return_exceptions=True)
        self.assertEqual(sum(isinstance(result, ValueError) for result in results), 1)
        self.assertEqual(results.count((None, 0)), 1)
        self.assertEqual(row(limiter)["inflight"], 1)
        self.assertEqual(row(limiter)["admitted_last_minute"], 1)
        await limiter.complete(workload, "same")
        self.assertEqual(row(limiter)["inflight"], 0)
        self.assertEqual(await limiter.admit(workload, "fresh"), (None, 0))
        await limiter.complete(workload, "fresh")

    async def test_cleanup_of_rejected_admission_cannot_make_room_for_an_extra_request(self):
        limiter = WorkloadLimiter([policy(capacity=1)])
        workload = limiter.get("fixture")
        self.assertEqual(await limiter.admit(workload, "active"), (None, 0))
        self.assertEqual((await limiter.admit(workload, "rejected"))[0],
                         "workload_concurrency_exceeded")
        await limiter.complete(workload, "rejected")
        self.assertEqual((await limiter.admit(workload, "extra"))[0],
                         "workload_concurrency_exceeded")
        self.assertEqual(row(limiter)["inflight"], 1)
        await limiter.complete(workload, "active")
        self.assertEqual(await limiter.admit(workload, "after-release"), (None, 0))
        await limiter.complete(workload, "after-release")
        self.assertEqual(row(limiter)["inflight"], 0)

    async def test_regular_completion_preserves_arrival_rate_accounting(self):
        limiter = WorkloadLimiter([policy(capacity=1, rate=1)])
        workload = limiter.get("fixture")
        self.assertEqual(await limiter.admit(workload, "first"), (None, 0))
        await limiter.complete(workload, "first")
        self.assertEqual(row(limiter)["inflight"], 0)
        self.assertEqual(row(limiter)["admitted_last_minute"], 1)
        category, retry_after = await limiter.admit(workload, "second")
        self.assertEqual(category, "workload_rate_exceeded")
        self.assertGreaterEqual(retry_after, 1)
        self.assertLessEqual(retry_after, 60)


if __name__ == "__main__":
    unittest.main()
