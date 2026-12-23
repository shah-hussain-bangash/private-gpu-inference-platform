"""A complete bounded smoke response is required before local promotion."""

import asyncio
import unittest

from platform_local.gateway import OUTPUT_LIMIT, PROBE_DELTA_LIMIT, create_app
from test_gateway import TOKEN, client_for
from test_release import OPERATOR, OPERATOR_TOKEN, change


class SmokeCompletionTests(unittest.IsolatedAsyncioTestCase):
    async def refused(self,backend):
        app=create_app(TOKEN,candidate_backend=backend,release_token=OPERATOR_TOKEN,timeout_seconds=.1)
        async with client_for(app) as client:
            row=(await change(client,'validate',0)).json()
            self.assertEqual(row['candidate_check'],'failed')
            self.assertEqual((await change(client,'promote',1)).status_code,409)
            self.assertEqual((await client.get('/internal/releases',headers=OPERATOR)).json()['active_revision'],'local-stable')

    async def test_late_backend_error_cannot_be_approved(self):
        async def backend(request):
            yield 'first'
            raise RuntimeError('PRIVATE-late-failure')
        await self.refused(backend)

    async def test_stall_after_first_delta_cannot_be_approved(self):
        async def backend(request):
            yield 'first'
            await asyncio.Event().wait()
        await self.refused(backend)

    async def test_invalid_later_delta_cannot_be_approved(self):
        async def backend(request):
            yield 'first'
            yield None
        await self.refused(backend)

    async def test_oversized_response_cannot_be_approved(self):
        async def backend(request):
            yield 'first'
            yield 'x'*OUTPUT_LIMIT
        await self.refused(backend)

    async def test_invalid_usage_cannot_be_approved(self):
        async def backend(request):
            yield 'first'
            request._usage=dict(prompt_tokens=1,completion_tokens=-1,total_tokens=0)
        await self.refused(backend)

    async def test_late_arabic_failure_is_not_hidden_by_successful_english(self):
        async def backend(request):
            yield 'first'
            if not request.messages[0].content.isascii():raise RuntimeError('PRIVATE-Arabic-failure')
        await self.refused(backend)

    async def test_excessive_empty_deltas_are_bounded_and_closed(self):
        closed=asyncio.Event()
        async def backend(request):
            try:
                yield 'first'
                for _ in range(PROBE_DELTA_LIMIT):yield ''
            finally:closed.set()
        await self.refused(backend)
        self.assertTrue(closed.is_set())

    async def test_fragmented_valid_bilingual_response_is_fully_consumed(self):
        closed=[]
        async def backend(request):
            try:
                yield ' '
                yield 'complete' if request.messages[0].content.isascii() else 'مكتمل'
            finally:closed.append(request.messages[0].content)
        app=create_app(TOKEN,candidate_backend=backend,release_token=OPERATOR_TOKEN)
        async with client_for(app) as client:
            self.assertEqual((await change(client,'validate',0)).json()['candidate_check'],'passed')
            self.assertEqual(len(closed),2)
            self.assertEqual((await change(client,'promote',1)).status_code,200)

    async def test_overlapping_validation_is_refused_without_second_probe(self):
        entered,proceed=asyncio.Event(),asyncio.Event()
        calls=0
        async def backend(request):
            nonlocal calls
            calls+=1;entered.set();await proceed.wait();yield 'complete'
        app=create_app(TOKEN,candidate_backend=backend,release_token=OPERATOR_TOKEN)
        async with client_for(app) as client:
            checking=asyncio.create_task(change(client,'validate',0))
            try:
                await asyncio.wait_for(entered.wait(),3)
                second=await asyncio.wait_for(change(client,'validate',0),1)
                self.assertEqual(second.status_code,409)
                self.assertEqual(second.json()['error']['category'],'candidate_validation_in_progress')
                self.assertEqual(calls,1)
            finally:
                proceed.set();await checking

    async def test_invalid_finish_reason_cannot_be_approved(self):
        async def backend(request):
            yield 'first'
            request._finish_reason='tool_calls'
        await self.refused(backend)

    async def test_old_approval_cannot_promote_during_revalidation(self):
        entered,proceed=asyncio.Event(),asyncio.Event()
        blocked=False
        async def backend(request):
            if blocked:
                entered.set()
                await proceed.wait()
            yield 'complete'
        app=create_app(TOKEN,candidate_backend=backend,release_token=OPERATOR_TOKEN)
        async with client_for(app) as client:
            await change(client,'validate',0);blocked=True
            checking=asyncio.create_task(change(client,'validate',1))
            try:
                await asyncio.wait_for(entered.wait(),3)
                promoted=await change(client,'promote',1)
            finally:
                proceed.set();await checking
            self.assertEqual(promoted.status_code,409)

    async def test_cancelled_revalidation_keeps_approval_revoked(self):
        entered,proceed=asyncio.Event(),asyncio.Event()
        blocked=False
        async def backend(request):
            if blocked:
                entered.set()
                await proceed.wait()
            yield 'complete'
        app=create_app(TOKEN,candidate_backend=backend,release_token=OPERATOR_TOKEN)
        async with client_for(app) as client:
            await change(client,'validate',0);blocked=True
            checking=asyncio.create_task(change(client,'validate',1))
            try:await asyncio.wait_for(entered.wait(),3)
            finally:
                checking.cancel()
                with self.assertRaises(asyncio.CancelledError):await checking
            state=(await client.get('/internal/releases',headers=OPERATOR)).json()
            self.assertEqual(state['candidate_check'],'pending')
            self.assertEqual((await change(client,'promote',1)).status_code,409)
            blocked=False
            self.assertEqual((await change(client,'validate',1)).json()['candidate_check'],'passed')
            self.assertEqual((await client.get('/metrics',headers={'Authorization':'Bearer '+TOKEN})).json()['active'],0)


if __name__=='__main__':unittest.main()
