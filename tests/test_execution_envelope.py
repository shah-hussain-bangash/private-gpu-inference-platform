"""Fabricated report metadata only; no model, held-out run or label approval."""
from copy import deepcopy
import json
import unittest

from rehearsal.quality_decision import load_contract
from rehearsal.workstation_provenance import final_provenance_gates


class ExecutionEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.policy, _ = load_contract()
        self.suite = dict(execution_status='completed', evaluation_status='completed',
                          finalization_status='completed', finalization_failures={},
                          report_stage='final-attempt')

    def gate(self, suite):
        return final_provenance_gates(suite, self.policy)['execution_completed']['passed']

    def test_complete_envelope_passes_only_the_execution_check(self):
        gates = final_provenance_gates(self.suite, self.policy)
        self.assertTrue(gates['execution_completed']['passed'])
        self.assertFalse(gates['baseline_artifacts']['passed'])
        self.assertFalse(gates['baseline_runtime_hardware']['passed'])

    def test_missing_or_contradictory_phases_cannot_pass(self):
        for key in self.suite:
            missing = deepcopy(self.suite)
            del missing[key]
            with self.subTest(missing=key):
                self.assertFalse(self.gate(missing))
        for change in (
            dict(execution_status='failed'), dict(evaluation_status='failed'),
            dict(evaluation_status='running'), dict(evaluation_status='not-started'),
            dict(finalization_status='failed'), dict(finalization_status='running'),
            dict(report_stage='pre-start'), dict(finalization_failures=None),
            dict(finalization_failures=[]), dict(finalization_failures=False),
            dict(finalization_failures={'runtime_stop':{'type':'TimeoutError'}}),
            dict(failure=None), dict(failure={}), dict(active_evaluation={}),
        ):
            with self.subTest(change=change):
                self.assertFalse(self.gate(self.suite | change))

    def test_failure_payload_is_not_echoed_by_execution_gate(self):
        suite = self.suite | dict(finalization_failures={'runtime_stop':{'type':'PRIVATE payload'}})
        gates = final_provenance_gates(suite, self.policy)
        self.assertFalse(gates['execution_completed']['passed'])
        self.assertNotIn('PRIVATE', json.dumps(gates))
