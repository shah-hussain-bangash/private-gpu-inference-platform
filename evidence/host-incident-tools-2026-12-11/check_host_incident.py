"""CPU arithmetic/scope controls over synthetic data and the sanitised observation."""
from copy import deepcopy
import unittest

from analyse_host_incident import analyse,memory


def fixture():
    return {'exhaustion_events':[{'system':{'SystemCommitLimit':126959747072,'SystemCommitCharge':126693232640},
        'event_at_utc':'2026-12-11T12:24:26.7763104Z','exhaustion_notification_at_utc':'2026-12-11T12:24:09.5306624Z',
        'raw_xml_sha256':'a'*64}],
        'current_counters':{'status':'read','samples':[
            {'commit limit':100,'committed bytes':50,'at_utc':'2026-12-11T12:44:13Z'},
            {'commit limit':120,'committed bytes':100,'at_utc':'2026-12-11T12:44:14Z'}]}}


class Controls(unittest.TestCase):
    def test_historical_byte_arithmetic_uses_binary_mib(self):
        result = memory(126959747072,126693232640)
        self.assertEqual(result['remaining_commit_bytes'],266514432)
        self.assertEqual(result['remaining_commit_mib'],254.16796875)
        self.assertAlmostEqual(result['commit_percent'],99.790079574,places=6)

    def test_current_points_do_not_replace_historical_limit_or_prove_recovery(self):
        result = analyse(fixture())
        self.assertEqual(result['minimum_post_incident_headroom_bytes'],20)
        self.assertEqual(result['historical_commit_observations'][0]['commit_limit_bytes'],126959747072)
        self.assertEqual(result['restart_cause'],'unconfirmed')
        self.assertEqual(result['release_decision'],'not evaluated')

    def test_empty_event_window_does_not_claim_no_incident(self):
        source = fixture()
        source['exhaustion_events'] = []
        result = analyse(source)
        self.assertEqual(result['finding'],'no exhaustion record in supplied observation')
        self.assertEqual(result['memory_leak'],'not established')

    def test_unavailable_current_counters_do_not_invent_headroom(self):
        source = fixture()
        source['current_counters'] = {'status':'query-failed','samples':[]}
        self.assertIsNone(analyse(source)['minimum_post_incident_headroom_bytes'])

    def test_invalid_commit_values_are_not_summarised_as_capacity(self):
        for limit,charge in ((0,0),(-1,0),(10,-1),(10,11),(True,0),(10,1.5)):
            with self.subTest(limit=limit,charge=charge),self.assertRaises(ValueError):
                memory(limit,charge)

    def test_input_is_not_backfilled_or_modified(self):
        source = fixture()
        before = deepcopy(source)
        result = analyse(source)
        self.assertEqual(source,before)
        self.assertAlmostEqual(result['historical_commit_observations'][0]['notification_to_event_seconds'],17.245648,places=6)


if __name__ == '__main__':
    unittest.main(verbosity=2)
