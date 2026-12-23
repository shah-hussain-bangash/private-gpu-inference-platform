"""Synthetic clocks/identity/liveness plus exact legacy replay; no native GPU access."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

from rehearsal.host_monitor_guard import assess
from rehearsal.windows_host_monitor import inspect_journal


NOW = datetime(2026,12,12,8,0,tzinfo=timezone.utc)
RUN = 'a'*32
IMPLEMENTATION = 'b'*64


def stamp(seconds):
    return (NOW+timedelta(seconds=seconds)).isoformat()


def prefix():
    base = {'schema_version':2,'run_id':RUN}
    return [dict(base,event='header',at_utc=stamp(-20),requested_samples=5,
                 interval_seconds=1,minimum_headroom_mib=1,implementation_sha256=IMPLEMENTATION),
        dict(base,event='sample',at_utc=stamp(-.1),measurement_started_at_utc=stamp(-.2),sample_index=1,
             memory={'commit_limit_bytes':10485760,'commit_charge_bytes':8388608,
                     'physical_total_bytes':20971520,'physical_available_bytes':1048576,
                     'remaining_commit_bytes':2097152},headroom_breached=False)]


class GuardTests(unittest.TestCase):
    def check(self,rows=None,tail='',**kwargs):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'journal.jsonl'
            if rows is not None:
                path.write_text(''.join(json.dumps(row)+'\n' for row in rows)+tail,encoding='utf-8')
            options = dict(expected_run_id=RUN,expected_implementation_sha256=IMPLEMENTATION,
                           expected_floor_mib=1,observer_alive=True,max_age_seconds=2,now=NOW)
            options.update(kwargs)
            return assess(path,**options)

    def test_current_bound_prefix_does_not_grant_workload_authority(self):
        result = self.check(prefix())
        self.assertEqual(result['status'],'current-within-observation-bound')
        self.assertEqual(result['reasons'],[])
        self.assertEqual(result['workload_authority'],'none')
        self.assertEqual(result['release_decision'],'not evaluated')

    def test_dead_or_unknown_observer_holds_even_with_fresh_valid_bytes(self):
        for alive in (False,None,1):
            with self.subTest(alive=alive):
                self.assertIn('observer-not-confirmed-running',self.check(prefix(),observer_alive=alive)['reasons'])

    def test_query_start_age_prevents_stalled_query_from_appearing_fresh(self):
        rows = prefix()
        rows[1]['measurement_started_at_utc'] = stamp(-10)
        result = self.check(rows)
        self.assertIn('stale-observation',result['reasons'])
        self.assertEqual(result['latest_measurement_age_seconds'],10)

    def test_exact_age_bound_is_inclusive_and_older_sample_holds(self):
        for age,expected in ((2,'current-within-observation-bound'),(2.001,'hold')):
            rows = prefix()
            rows[1]['measurement_started_at_utc'] = stamp(-age)
            self.assertEqual(self.check(rows)['status'],expected)

    def test_future_measurement_or_record_holds(self):
        for kind in ('start','write'):
            rows = prefix()
            rows[1]['at_utc'] = stamp(1)
            if kind=='start': rows[1]['measurement_started_at_utc'] = stamp(.1)
            self.assertIn('future-clock-observation',self.check(rows)['reasons'])

    def test_unaware_or_backward_clock_is_invalid(self):
        for value in ('2026-12-12T08:00:00',stamp(-30)):
            rows = prefix()
            rows[1]['measurement_started_at_utc'] = value
            self.assertIn('journal-missing-or-invalid',self.check(rows)['reasons'])

    def test_missing_header_only_and_partial_tail_hold(self):
        self.assertIn('journal-missing-or-invalid',self.check()['reasons'])
        self.assertIn('no-complete-sample',self.check(prefix()[:1])['reasons'])
        result = self.check(prefix(),tail='{"schema_version":')
        self.assertEqual(result['status'],'hold')
        self.assertIn('partial-tail',result['reasons'])

    def test_expected_run_implementation_and_floor_must_match(self):
        for overrides,reason in (({'expected_run_id':'c'*32},'run-identity-mismatch'),
                ({'expected_implementation_sha256':'d'*64},'implementation-mismatch'),
                ({'expected_floor_mib':2},'observation-floor-mismatch')):
            with self.subTest(reason=reason):
                self.assertIn(reason,self.check(prefix(),**overrides)['reasons'])

    def test_mixed_runs_or_wrong_numeric_types_are_invalid(self):
        for kind in ('run','index','headroom','version'):
            rows = prefix()
            if kind=='run': rows[1]['run_id'] = 'c'*32
            if kind=='index': rows[1]['sample_index'] = True
            if kind=='headroom': rows[1]['memory']['remaining_commit_bytes'] = False
            if kind=='version': rows[1]['schema_version'] = True
            self.assertIn('journal-missing-or-invalid',self.check(rows)['reasons'])

    def test_recorded_breach_holds_before_terminal(self):
        rows = prefix()
        rows[1]['memory'].update(commit_charge_bytes=10485760,remaining_commit_bytes=0)
        rows[1]['headroom_breached'] = True
        self.assertIn('headroom-breach',self.check(rows)['reasons'])

    def test_measurement_error_holds_while_last_sample_is_fresh(self):
        rows = prefix()+[dict(schema_version=2,run_id=RUN,event='measurement-error',
                             at_utc=stamp(-.05),sample_index=2,error_type='OSError')]
        self.assertIn('measurement-error-recorded',self.check(rows)['reasons'])

    def test_terminal_and_exhausted_budget_cannot_be_current(self):
        rows = prefix()
        rows[0]['requested_samples'] = 1
        self.assertIn('observation-budget-exhausted',self.check(rows)['reasons'])
        rows.append(dict(schema_version=2,run_id=RUN,event='terminal',at_utc=stamp(-.05),
            outcome='samples-completed',samples_written=1,exit_code=0,
            release_decision='not evaluated',workload_authority='none'))
        self.assertIn('observer-terminal-recorded',self.check(rows)['reasons'])

    def test_legacy_archives_replay_exactly_but_cannot_be_live_evidence(self):
        root = Path(__file__).resolve().parents[1]
        report = json.loads((root/'evidence/windows-host-monitor-trial-2026-12-11.json').read_bytes())
        for trial in report['trials']:
            path = root/'evidence'/trial['journal_name']
            self.assertEqual(inspect_journal(path),trial['journal'])
            result = assess(path,expected_run_id=RUN,expected_implementation_sha256=IMPLEMENTATION,
                expected_floor_mib=1024,observer_alive=True,max_age_seconds=2,now=NOW)
            self.assertEqual(result['status'],'hold')
            self.assertIn('unbound-legacy-protocol',result['reasons'])

    def test_invalid_contract_or_check_clock_is_not_processed(self):
        for overrides in ({'max_age_seconds':float('nan')},{'max_age_seconds':0},
                          {'expected_run_id':'bad'},{'expected_floor_mib':True},
                          {'now':datetime(2026,12,12)}):
            with self.subTest(overrides=overrides),self.assertRaises(ValueError):
                self.check(prefix(),**overrides)

    def test_guard_does_not_rewrite_supplied_rows(self):
        rows = prefix()
        before = deepcopy(rows)
        self.check(rows)
        self.assertEqual(rows,before)


if __name__ == '__main__':
    unittest.main()
