"""Keep required overload fields strict while allowing additive client metadata."""
import unittest

import httpx

from rehearsal.burst_admission import reject


class BurstErrorContractTests(unittest.IsolatedAsyncioTestCase):
    async def response(self, body, *, status=429, headers=None):
        if headers is None:
            headers={'X-Request-ID':'fixture-request','Retry-After':'1'}
        async with httpx.AsyncClient(base_url='http://fixture',transport=httpx.MockTransport(
            lambda request: httpx.Response(status,headers=headers,json=body)
        )) as client:
            return await reject(client,'synthetic prompt')

    async def test_minimal_and_additive_error_fields_keep_the_contract(self):
        core={'category':'capacity_exceeded','request_id':'fixture-request'}
        for error in [core,{**core,'message':'capacity_exceeded','code':'capacity_exceeded','type':'invalid_request_error'}]:
            request_id,elapsed=await self.response({'error':error})
            self.assertEqual(request_id,'fixture-request')
            self.assertGreaterEqual(elapsed,0)

    async def test_wrong_or_missing_required_fields_are_rejected(self):
        core={'category':'capacity_exceeded','request_id':'fixture-request'}
        for error in [{**core,'request_id':'different'},{**core,'category':'other'},
                      {'category':'capacity_exceeded'},None]:
            with self.subTest(error=error), self.assertRaises(RuntimeError):
                await self.response({'error':error})
        for headers in [{'Retry-After':'1'}, {'X-Request-ID':'fixture-request','Retry-After':'2'},
                        {'X-Request-ID':'fixture-request'}]:
            with self.subTest(headers=headers), self.assertRaises(RuntimeError):
                await self.response({'error':core},headers=headers)
        with self.assertRaises(RuntimeError):
            await self.response([])
        with self.assertRaises(RuntimeError):
            await self.response({'error':core},status=200)
