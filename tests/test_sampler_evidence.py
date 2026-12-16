"""Malformed synthetic responses cannot become accepted evaluation samples."""

import json
import unittest

import httpx

from platform_local.benchmark import FIXTURES, run, sample
from rehearsal.evaluate import DATASET, evaluate, load_dataset


def native(answer):
    return [json.dumps({'type': 'delta', 'delta': answer}), '{"type":"completed"}']


def chunk(content=None, reason=None, **changes):
    frame = {'object': 'chat.completion.chunk', 'choices': [
        {'index': 0, 'delta': {'content': content}, 'finish_reason': reason}]}
    frame.update(changes)
    return frame


def response(frames):
    return httpx.Response(200, headers={'content-type': 'text/event-stream'},
                          text=''.join('data: ' + frame + '\n\n' for frame in frames))


class SamplerEvidenceTests(unittest.IsolatedAsyncioTestCase):
    async def inspect(self, frames, fixture):
        self.outputs, self.events, self.failures = [], [], []
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(
                lambda _: response(frames))) as client:
            return await sample(client, fixture, observe_output=self.outputs.append,
                                observe_event=self.events.append, observe_failure=self.failures.append)

    async def refuse(self, frames, fixture):
        result = await self.inspect(frames, fixture)
        self.assertEqual(result[1], 'transport_or_protocol_error')
        self.assertFalse(result[4])
        self.assertEqual(self.outputs, [])
        self.assertEqual(self.events, [])
        self.assertNotIn('PRIVATE', json.dumps(self.failures))

    async def test_nonobject_json_is_a_recorded_failure(self):
        for fixture in FIXTURES:
            for value in ([], None, 1, 'PRIVATE'):
                with self.subTest(language=fixture[0], value=value):
                    await self.refuse([json.dumps(value)], fixture)

    async def test_duplicate_native_type_cannot_overwrite_failure(self):
        for fixture in FIXTURES:
            with self.subTest(language=fixture[0]):
                raw = '{"type":"backend_failure","type":"delta","delta":' + json.dumps(fixture[2]) + '}'
                await self.refuse([raw, '{"type":"completed"}'], fixture)

    async def test_duplicate_nested_content_cannot_overwrite_an_answer(self):
        for fixture in FIXTURES:
            with self.subTest(language=fixture[0]):
                raw = ('{"object":"chat.completion.chunk","choices":[{"index":0,"delta":'
                       '{"content":"PRIVATE","content":' + json.dumps(fixture[2]) + '},"finish_reason":"stop"}]}')
                await self.refuse([raw, '[DONE]'], fixture)

    async def test_nonfinite_metadata_cannot_hide_in_a_valid_delta(self):
        for fixture in FIXTURES:
            for value in ('NaN', 'Infinity', '-Infinity', '1e999'):
                with self.subTest(language=fixture[0], value=value):
                    raw = '{"type":"delta","delta":' + json.dumps(fixture[2]) + ',"extra":' + value + '}'
                    await self.refuse([raw, '{"type":"completed"}'], fixture)

    async def test_standard_choice_shape_and_index_must_be_unambiguous(self):
        for fixture in FIXTURES:
            valid = chunk(fixture[2], 'stop')['choices'][0]
            choices = [None, {}, [None], ['PRIVATE'], [valid, valid],
                       [{**valid, 'index': True}], [{**valid, 'index': 1}],
                       [{k: v for k, v in valid.items() if k != 'index'}],
                       [{**valid, 'delta': None}]]
            for value in choices:
                with self.subTest(language=fixture[0], choices=value):
                    await self.refuse([json.dumps(chunk(choices=value)), '[DONE]'], fixture)

    async def test_invalid_text_is_rejected_before_observation_callbacks(self):
        for fixture in FIXTURES:
            for value in (None, {}, [], 1, '\ud800'):
                with self.subTest(language=fixture[0], value=repr(value)):
                    await self.refuse(native(value), fixture)

    async def test_error_field_takes_precedence_over_standard_answer(self):
        for fixture in FIXTURES:
            with self.subTest(language=fixture[0]):
                frame = chunk(fixture[2], 'stop', error={'message': 'PRIVATE'})
                result = await self.inspect([json.dumps(frame), '[DONE]'], fixture)
                self.assertEqual(result[1], 'backend_failure')
                self.assertFalse(result[4])
                self.assertEqual(self.outputs, [])
                self.assertEqual(self.events, [])

    async def test_empty_native_delta_is_not_a_completed_sample(self):
        for fixture in FIXTURES:
            with self.subTest(language=fixture[0]):
                result = await self.inspect(native(''), fixture)
                self.assertEqual(result[1], 'empty_output')
                self.assertFalse(result[4])
                self.assertEqual(self.outputs, [])
                self.assertEqual(self.events, [])

    async def test_supported_native_answers_remain_exact_in_both_languages(self):
        for fixture in FIXTURES:
            with self.subTest(language=fixture[0]):
                result = await self.inspect(native(fixture[2]), fixture)
                self.assertEqual(result[1], 'completed')
                self.assertTrue(result[4])
                self.assertEqual(self.outputs, [fixture[2]])
                self.assertEqual(self.events, ['first_delta'])

    async def test_supported_standard_answers_keep_completion_policy(self):
        for fixture in FIXTURES:
            for reason in ('stop', 'length'):
                with self.subTest(language=fixture[0], reason=reason):
                    frames = [json.dumps(chunk()), json.dumps(chunk(fixture[2])),
                              json.dumps(chunk(reason=reason)),
                              json.dumps({'object': 'chat.completion.chunk', 'choices': []}), '[DONE]']
                    result = await self.inspect(frames, fixture)
                    self.assertEqual(result[1], 'completed')
                    self.assertTrue(result[4])

    async def test_load_keeps_failed_requests_in_language_denominators(self):
        def handler(request):
            prompt = json.loads(request.content)['messages'][0]['content']
            return response(['[]'] if prompt == FIXTURES[0][1] else native(FIXTURES[1][2]))
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
            report = await run(client, 4, 2, 0, run_label='synthetic-malformed')
        self.assertEqual(report['outcomes'], {'transport_or_protocol_error': 2, 'completed': 2})
        self.assertEqual(report['exact_match'], {'en': {'attempted': 2, 'matched': 0},
                                                 'ar': {'attempted': 2, 'matched': 2}})

    async def test_quality_keeps_entire_exposed_case_inventory_after_bad_response(self):
        _, _, cases = load_dataset(DATASET)
        queue = iter(cases)
        def handler(_):
            case = next(queue)
            return response(['[]'] if case['id'] == cases[0]['id'] else native(case['expected']))
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
            report = await evaluate(client, label='synthetic-malformed', revision='a' * 40,
                                    environment='protocol-fixture', dataset_path=DATASET)
        self.assertEqual(report['status'], 'incomplete_serving')
        self.assertEqual([case['id'] for case in report['cases']], [case['id'] for case in cases])
        self.assertEqual(report['cases'][0]['outcome'], 'transport_or_protocol_error')
        self.assertFalse(report['cases'][0]['exact_match'])
        self.assertEqual(sum(row['attempted'] for row in report['by_language'].values()), len(cases))
        self.assertEqual(sum(row['completed'] for row in report['by_language'].values()), len(cases) - 1)


if __name__ == '__main__':
    unittest.main()
