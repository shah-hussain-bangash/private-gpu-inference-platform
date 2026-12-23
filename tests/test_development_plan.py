"""Plan preflight only; no inference, hardware access or real label approval."""

from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rehearsal.workstation_runner import development, development_plan


class DevelopmentPlanTests(unittest.IsolatedAsyncioTestCase):
    def args(self, **changes):
        return SimpleNamespace(**({'variants':['task-routed','bilingual-fields-v4-dev'],
            'datasets':['bilingual-v1','bilingual-workstation-challenge-v1']} | changes))

    def test_valid_plan_preserves_order_and_snapshots_caller_lists(self):
        args = self.args()
        plan = development_plan(args)
        self.assertEqual(plan,(('task-routed','bilingual-fields-v4-dev'),
            ('bilingual-v1','bilingual-workstation-challenge-v1')))
        args.variants.reverse()
        args.datasets.clear()
        self.assertEqual(plan[0][0],'task-routed')
        self.assertEqual(len(plan[1]),2)
        self.assertEqual(development_plan(self.args(datasets=('bilingual-holdout-v1',)))[1],
            ('bilingual-holdout-v1',))  # Old exposed regression data remains allowed.

    async def test_invalid_plans_fail_before_any_input_metadata_runtime_or_output_work(self):
        invalid = [self.args(**{key:value}) for key,values in (
            ('variants',[None,[], 'task-routed', ['PRIVATE-unknown'],[{}],['task-routed']*2]),
            ('datasets',[None,[], 'bilingual-v1', ['PRIVATE-unknown'],[{}],
                ['bilingual-v1']*2,['bilingual-v1','bilingual-heldout-v2']])) for value in values]
        invalid.append(SimpleNamespace())
        targets = ('Path.read_bytes','Path.write_text','write_report','subprocess.check_output','source_fingerprint',
            'OwnedVllm','artifact_manifest','evaluate','create_app')
        for args in invalid:
            with ExitStack() as stack:
                mocks = [stack.enter_context(patch('rehearsal.workstation_runner.'+target)) for target in targets]
                with self.assertRaisesRegex(ValueError,'Development plan') as error:
                    await development(args)
                self.assertNotIn('PRIVATE',str(error.exception))
                for mock in mocks:
                    mock.assert_not_called()
