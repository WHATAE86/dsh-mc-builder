"""Build-stage scheduling on generated team plans; no live model calls."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
import studio_budget as budget
import studio_schedule as schedule
import studio_team as team
import studio_zones as zones


def roles(result):
    return [c['role'] for c in result['calls']]


class BuildScheduling(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name).resolve()
        self.site = dict(
            size=[8, 8, 4], ground_y=0,
            zones=[dict(id='hall', name='厅', kind='building', rect=[0, 3, 0, 3], max_y=6),
                   dict(id='road', name='路', kind='road', rect=[4, 7, 0, 3])],
            assignments=dict(hall=dict(lead='builders', builders=['builders', 'roofers']),
                             road=dict(lead='lead', builders=['landscape'])))
        self.plan = self.make_plan(builders=1, roofers=1, landscape=1)
        self.calls = team.dispatch_calls(self.plan, stage='build')

    def make_plan(self, **workers):
        cfg = dict(maxAgents=8, projectLimit=40, scheduling='dependencies', customTeam=dict(designers=1, **workers))
        return team.make_plan('厅与路', self.out, mode='custom', size=self.site['size'], data_version=5023,
                              settings=cfg)

    def save(self, **fields):
        (self.out / '总体规划.json').write_text(json.dumps(dict(self.site, **fields)), encoding='utf8')

    def ready(self, todo=None, pending=(), slots=35):
        result = schedule.ready(self.out, self.plan, self.calls if todo is None else todo, pending, slots)
        self.assertEqual(result['errors'], [])
        return result

    def test_master_dispatches_15_actual_workers_under_35_seats_without_budget_mutation(self):
        cfg = dict(maxAgents=35, projectLimit=40, tokenBudget=300000, scheduling='dependencies')
        plan = team.make_plan('厅与路', self.out, mode='master', size=self.site['size'],
                              data_version=5023, settings=cfg)
        self.assertEqual(plan['settings']['scheduling'], 'dependencies')
        self.assertEqual(budget.parallel_limit(plan['settings']), 35)
        self.assertEqual(len(plan['builders']), 15)
        before = deepcopy(plan)
        todo = team.dispatch_calls(plan, stage='build')
        result = schedule.ready(self.out, plan, todo, [], 35 - 1)
        self.assertEqual(roles(result), [m['role'] for m in plan['builders']])
        self.assertEqual(len(set(roles(result))), 15)
        self.assertEqual(plan, before)

    def test_refill_while_one_worker_is_slow_without_double_counting_slots(self):
        first = self.ready(slots=2)
        self.assertEqual(roles(first), ['builders', 'roofers'])
        self.assertEqual(first['waiting'], ['landscape'])
        todo = [self.calls[0], self.calls[2]]
        self.assertEqual(roles(self.ready(todo, ['builders'], 1)), ['landscape'])
        self.assertEqual(roles(self.ready(todo, ['builders', 'landscape'], 33)), [])
        self.assertEqual(self.ready(todo, ['builders'], 0)['waiting'], ['landscape'])
        self.assertEqual(self.ready()['calls'], self.calls)

    def test_shared_zone_locks_include_new_and_inflight_but_not_unsent(self):
        self.save()
        first = self.ready()
        self.assertEqual(roles(first), ['builders', 'landscape'])
        self.assertEqual(first['blocked'], {'roofers': ['builders']})
        self.assertEqual(roles(self.ready(pending=['roofers'])), ['landscape'])
        self.assertEqual(roles(self.ready(self.calls[1:], ['landscape'])), ['roofers'])
        # Reverse dependency must not create an artificial cycle with the mutex.
        self.save(buildDependencies={'builders': ['roofers']})
        self.assertEqual(roles(self.ready()), ['roofers', 'landscape'])

    def test_dependencies_block_even_unissued_predecessors_and_all_must_finish(self):
        self.save(buildDependencies={'landscape': ['builders', 'roofers']},
                  buildWriteY={'hall': {'builders': [0, 3], 'roofers': [4, 6]}})
        first = self.ready(list(reversed(self.calls)), slots=1)
        self.assertEqual(roles(first), ['roofers'])
        self.assertEqual(first['blocked'], {'landscape': ['builders', 'roofers']})
        self.assertEqual(first['waiting'], ['builders'])
        self.assertEqual(roles(self.ready(self.calls[1:], ['roofers'])), [])
        self.assertEqual(roles(self.ready(self.calls[2:])), ['landscape'])

    def test_every_shared_zone_needs_nonoverlapping_inclusive_bands(self):
        self.site['assignments']['road']['builders'].extend(['builders', 'roofers'])
        bands = {'hall': {'builders': [0, 3], 'roofers': [4, 6]}}
        for road in ({}, {'builders': [0, 1]}, {'builders': [0, 1], 'roofers': [1, 7]}):
            with self.subTest(road=road):
                self.save(buildWriteY=dict(bands, road=road))
                self.assertEqual(roles(self.ready()), ['builders'])
        self.save(buildWriteY=dict(bands, road={'builders': [0, 1], 'roofers': [2, 7]}))
        before = deepcopy(self.calls)
        first = self.ready()
        self.assertEqual(roles(first), ['builders', 'roofers'])
        self.assertEqual(first['blocked'], {'landscape': ['builders', 'roofers']})
        self.assertIn('"road":[2,7]', first['calls'][1]['args']['prompt'])
        self.assertEqual(self.calls, before)

    def test_zone_checker_enforces_floor_and_ceiling_also_inside_fills(self):
        self.site['assignments']['road']['builders'].append('roofers')
        self.save(buildWriteY={'hall': {'roofers': [4, 6]}, 'road': {'roofers': [1, 5]}})
        args = (self.out, self.plan, self.plan['builders'][1])
        self.assertFalse(zones.validate_build(*args, [[1, 4, 1, 'stone'], [5, 1, 2, 'stone']]))
        self.assertTrue(zones.validate_build(*args, [[1, 3, 1, 'stone']]))
        self.assertFalse(zones.validate_fills(*args, [[1, 5, 4, 5, 1, 2, 'stone']]))
        self.assertTrue(zones.validate_fills(*args, [[1, 5, 3, 5, 1, 2, 'stone']]))
        self.assertTrue(zones.validate_fills(*args, [[1, 5, 4, 6, 1, 2, 'stone']]))

    def test_only_same_job_contest_bypasses_zone_mutex_not_dependencies(self):
        self.plan = self.make_plan(builders=2, roofers=1, landscape=1)
        self.calls = team.dispatch_calls(self.plan, stage='build')
        self.site['assignments']['hall']['builders'].append('builders-2')
        self.save()
        for mode in ('split', 'hybrid', 'compete'):
            self.plan['settings']['management'] = dict(collaboration={'builders': mode, 'roofers': 'compete'})
            expected = ['builders', 'builders-2', 'landscape'] if mode == 'compete' else ['builders', 'landscape']
            self.assertEqual(roles(self.ready()), expected)
        self.save(buildDependencies={'builders-2': ['builders']})
        self.assertEqual(roles(self.ready()), ['builders', 'landscape'])

    def test_invalid_rules_fail_closed(self):
        for deps, message in [({'roofers': ['builders'], 'builders': ['landscape'], 'landscape': ['roofers']}, '成环'),
                              ({'roofers': ['roofers']}, '成环'), ({'designers': []}, '未知'),
                              ({'roofers': ['lead']}, '未知'), ({'roofers': 'builders'}, '列表'),
                              ({'builders': [{}]}, '列表'), ({'builders': ['roofers'] * 2}, '重复'), (None, '依赖')]:
            with self.subTest(deps=deps):
                self.save(buildDependencies=deps)
                self.assertIn(message, ''.join(schedule.validate(self.out, self.plan)))
                result = schedule.ready(self.out, self.plan, self.calls, [], 34)
                self.assertTrue(result['errors'])
                self.assertFalse(result['calls'])
        for bands in [None, {'hall': True}, {'ghost': {}}, {'hall': {'landscape': [0, 1]}},
                      *({'hall': {'roofers': v}} for v in ([True, 3], [-1, 0], [5, 4], [0, 7], [1], None))]:
            with self.subTest(bands=bands):
                self.save(buildWriteY=bands)
                self.assertIn('buildWriteY', ''.join(schedule.validate(self.out, self.plan)))

    def test_no_batch_rejects_required_splits_and_waits_for_whole_capacity(self):
        self.plan['settings']['autoBatch'] = False
        self.save()
        self.assertIn('autoBatch', ''.join(schedule.validate(self.out, self.plan)))
        bands = {'hall': {'builders': [0, 2], 'roofers': [3, 6]}}
        self.save(buildWriteY=bands, buildDependencies={'landscape': ['builders']})
        self.assertIn('autoBatch', ''.join(schedule.validate(self.out, self.plan)))
        self.save(buildWriteY=bands)
        self.assertEqual(roles(self.ready(slots=2)), [])
        self.assertEqual(len(roles(self.ready(slots=3))), 3)

    def test_legacy_keeps_barrier_and_build_selection_never_crosses_stages(self):
        self.save(buildDependencies={'builders': ['builders']})
        self.plan['settings'].pop('scheduling')
        self.assertEqual(schedule.validate(self.out, self.plan), [])
        self.assertEqual(roles(self.ready(pending=['roofers'])), [])
        self.assertEqual(self.ready()['calls'], self.calls)
        for stage in ('prepare', 'design', 'fusion-build', 'review'):
            mixed = [self.calls[0], dict(self.calls[1], stage=stage)]
            result = schedule.ready(self.out, self.plan, mixed, [], 34)
            self.assertFalse(result['calls'])
            self.assertTrue(result['errors'])


if __name__ == '__main__':
    unittest.main()
