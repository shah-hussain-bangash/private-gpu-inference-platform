import tempfile
import unittest
from pathlib import Path

from platform_local.health_watch import HealthTransitions
from platform_local.incident_journal import IncidentJournal


class JournalTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(root) / "incidents.sqlite3"
        self.journal = IncidentJournal(self.path)
        transitions = HealthTransitions(failures=1, recoveries=1)
        self.outage = transitions.observe("upstream_unready")
        self.recovery = transitions.observe("healthy")

    def test_reopen_preserves_events_and_acknowledgement(self):
        self.journal.record({**self.outage, "private_payload": "discard this field"})
        self.journal.record(self.recovery)
        reopened = IncidentJournal(self.path, create=False)
        receipt = reopened.acknowledge(self.outage["event_id"], "fixture-operator")
        self.assertEqual(receipt["acknowledged_by"], "fixture-operator")
        newest, oldest = IncidentJournal(self.path, create=False).entries()
        self.assertEqual(newest["event_id"], self.recovery["event_id"])
        self.assertIsNone(newest["acknowledged_by"])
        self.assertEqual(oldest, receipt)
        self.assertNotIn("private_payload", oldest)

    def test_event_replay_is_idempotent_and_conflicting_content_is_rejected(self):
        self.journal.record(self.outage)
        self.journal.record(self.outage)
        self.assertEqual(len(self.journal.entries()), 1)
        with self.assertRaisesRegex(ValueError, "different content"):
            self.journal.record({**self.outage, "state": "gateway_unavailable"})

    def test_acknowledgement_does_not_overwrite_existing_operator_or_time(self):
        self.journal.record(self.outage)
        event_id = self.outage["event_id"]
        first = self.journal.acknowledge(event_id, "operator-one")
        self.assertEqual(self.journal.acknowledge(event_id, "operator-one"), first)
        with self.assertRaisesRegex(ValueError, "another operator"):
            self.journal.acknowledge(event_id, "operator-two")
        self.assertEqual(self.journal.entries(), [first])

    def test_recovery_cannot_be_acknowledged_as_an_outage(self):
        self.journal.record(self.recovery)
        with self.assertRaisesRegex(ValueError, "existing unhealthy"):
            self.journal.acknowledge(self.recovery["event_id"], "fixture-operator")
