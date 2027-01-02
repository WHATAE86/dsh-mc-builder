import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

S = Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'
sys.path.insert(0, str(S))
import studio_team as team
import studio_zones as zones


class StudioZonesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.file = self.out / '总体规划.json'
        self.site = {
            'size': [8, 6, 5], 'ground_y': 0, 'style': {'palette': '灰瓦白墙'},
            'zones': [
                dict(id='hall', name='主厅', kind='building', rect=[0, 3, 0, 4], max_y=4),
                dict(id='walk', name='主路', kind='road', polygon=[[4, 0], [7, 0], [7, 4], [4, 4]])],
            'interfaces': [{'from': 'hall', 'to': 'walk', 'at': [3, 1, 2], 'axis': 'x', 'group': 'main'}],
            'assignments': {'hall': dict(lead='builders', builders=['builders', 'roofers']),
                            'walk': dict(lead='lead', builders=['landscape'])}}
        self.plan = self.make_team(designers=1, builders=1, roofers=1, landscape=1)
        self.member = self.plan['builders'][0]

    def make_team(self, **counts):
        return team.make_plan('主厅与步道', self.out, mode='custom', data_version=5023,
                              settings={'customTeam': counts, 'projectLimit': 30}, size=self.site['size'])

    def save(self):
        self.file.write_text(json.dumps(self.site, ensure_ascii=False), encoding='utf8')

    def test_missing_file_and_legacy_without_workers(self):
        call = team.dispatch_calls(self.plan, stage='build')[0]
        self.assertEqual(zones.augment(self.out, self.plan, call), call)
        self.assertEqual(zones.scopes(self.out, self.plan), {})
        self.assertEqual(zones.validate(self.out, self.plan), [])
        self.assertEqual(zones.validate_build(self.out, self.plan, self.member, None), [])
        self.assertEqual(zones.validate_fills(self.out, self.plan, self.member, None), [])
        del self.site['assignments']
        self.save()
        for mode in ('energy', 'standard', 'master'):
            plan = team.make_plan('临水小馆', self.out, mode=mode, data_version=5023, size=self.site['size'],_legacy_demo=True)
            self.assertEqual(zones.validate(self.out, plan), [])
            self.assertEqual(zones.scopes(self.out, plan), {'lead': ['hall', 'walk']})
            self.assertTrue(zones.gaps(plan))
            if mode == 'energy':
                self.assertEqual(set(zones.duties(plan).values()), {'lead'})
            else:
                self.assertIn(zones.duties(plan)['艺术总监'], [m['role'] for m in plan['roles']])
                self.assertIn('总体规划', zones.augment(self.out, plan, team.dispatch_calls(plan)[0])['args']['prompt'])

    def test_duties_use_existing_roles_and_distinguish_construction(self):
        self.save()
        original = copy.deepcopy(self.plan)
        self.assertEqual(zones.validate(self.out, self.plan), [])
        self.assertEqual(zones.scopes(self.out, self.plan), {'lead': ['walk'], 'landscape': ['walk'],
                                                           'builders': ['hall'], 'roofers': ['hall']})
        self.assertEqual(zones.duties(self.plan), {'艺术总监': 'designers', '接口协调': 'builders',
                         '玩家体验': 'lead', '地形': 'landscape', '灯光': 'landscape'})
        self.assertIn('独立验收', ''.join(zones.gaps(self.plan)))
        full = self.make_team(planners=1, designers=1, builders=1, landscape=1, decorators=1, access=1)
        self.assertEqual(zones.gaps(full), [])
        draft = zones.augment(self.out, self.plan, team.dispatch_calls(self.plan)[0])['args']['prompt']
        self.assertIn('设计草稿', draft)
        call = team.dispatch_calls(self.plan, stage='build')[0]
        before = copy.deepcopy(call)
        brief = zones.augment(self.out, self.plan, call)['args']['prompt']
        for key in ('全尺寸施工', '接口协调', '主厅', '灰瓦白墙', '[3,1,2]', 'roofers'):
            self.assertIn(key, brief)
        self.assertNotIn('主路', brief)
        self.assertEqual(call, before)
        self.assertEqual(self.plan, original)

    def test_draft_only_assembly_uses_empty_base_and_visible_roles(self):
        self.site['draftOnly'] = True
        self.save()
        call = team.dispatch_calls(self.plan, stage='build')[0]
        prompt = zones.augment(self.out, self.plan, call)['args']['prompt']
        self.assertIn('从空场', prompt)
        self.assertIn('"neighbor":[4,1,2]', prompt)
        self.assertTrue(zones.validate_build(self.out, self.plan, self.plan['roles'][0], [[1, 1, 1, 'stone']]))
        self.site['draftOnly'] = 'false'
        self.save()
        self.assertIn('draftOnly', ''.join(zones.validate(self.out, self.plan)))

    def test_missing_and_conflicting_assignments(self):
        cases = [(None, '无人负责'), (dict(lead=['roofers', 'builders'], builders=[]), '责任冲突'),
                 (dict(lead='builders', builders=['roofers']), '责任冲突'),
                 (dict(lead='lead', builders=['builders', 'builders']), '重复'),
                 (dict(lead='lead', builders=['roofers', 'designers']), '缺少施工席位'),
                 (dict(lead='lead', builders=[]), '未分配施工区域')]
        for entry, text in cases:
            with self.subTest(entry=entry):
                if entry is None:
                    del self.site['assignments']['hall']
                else:
                    self.site['assignments']['hall'] = entry
                self.save()
                self.assertIn(text, ''.join(zones.validate(self.out, self.plan)))
        self.file.write_text('{"assignments":{},"assignments":{}}', encoding='utf8')
        self.assertIn('重复', ''.join(zones.validate(self.out, self.plan)))
        self.file.write_text('null', encoding='utf8')
        self.assertTrue(zones.validate(self.out, self.plan))

    def test_competing_seats_need_same_scope_but_split_can_differ(self):
        plan = self.make_team(designers=1, builders=2)
        hall, walk = self.site['assignments'].values()
        hall['builders'] = ['builders']
        walk['builders'] = ['builders-2']
        self.save()
        self.assertEqual(zones.validate(self.out, plan), [])
        plan['settings']['management'] = {'collaboration': {'builders': 'compete'}}
        self.assertIn('竞选', ''.join(zones.validate(self.out, plan)))
        hall['builders'] = walk['builders'] = ['builders', 'builders-2']
        self.save()
        self.assertEqual(zones.validate(self.out, plan), [])
        winner = plan['builders'][1]
        selected = dict(plan, builders=[winner])
        self.assertEqual(zones.validate_build(self.out, selected, winner, [(2, 2, 2, 'stone')]), [])

    def test_ingress_boundary_height_and_protected_cells(self):
        self.site['boundary'] = [[1, 0], [7, 0], [7, 4], [1, 4]]
        self.save()
        def check(*points):
            return zones.validate_build(self.out, self.plan, self.member, ((*p, 'stone') for p in points))
        self.assertEqual(check((1, 0, 0), (3, 4, 4)), [])
        for point in [(0, 0, 1), (4, 1, 0), (2, 5, 2), (1, -1, 0), (True, 0, 3), (2, 1, 5)]:
            self.assertTrue(check(point), point)
        self.site['interfaces'][0]['at'][0] = 2
        self.save()
        self.assertIn('接口', ''.join(zones.validate(self.out, self.plan)))
        self.site['interfaces'][0]['at'][0] = 3
        self.site['zones'].append(dict(id='void', name='留白', kind='reserve', rect=[2, 2, 2, 2]))
        for kind in ('reserve', 'sky', 'forbidden'):
            self.site['zones'][-1]['kind'] = kind
            self.save()
            self.assertTrue(check((2, 0, 2)))
            self.assertTrue(zones.validate_fills(self.out, self.plan, self.member, [[1, 3, 0, 4, 1, 3, 'stone']]))
        self.site['assignments']['void'] = dict(lead='builders', builders=['builders'])
        self.save()
        self.assertIn('禁建', ''.join(zones.validate(self.out, self.plan)))
        self.assertTrue(check((2, 0, 2)))

    def test_fills_check_full_footprint_without_y_expansion(self):
        self.save()
        def check(box):
            return zones.validate_fills(self.out, self.plan, self.member, iter([(*box, 'stone')]))
        self.assertEqual(check((0, 3, 0, 4, 0, 4)), [])
        for box in [(0, 4, 0, 1, 0, 4), (1, 2, 3, 5, 0, 1), (0, 3, 3, 0, 1, 1), (0, 0, 0)]:
            self.assertTrue(check(box), box)
        self.site = {'size': [250, 1000, 250], 'zones': [dict(id='big', name='整区', kind='nature', rect=[0, 249, 0, 249])],
                     'assignments': {'big': dict(lead='builders', builders=['builders'])}}
        self.save()
        self.assertIn('尺寸', ''.join(zones.validate(self.out, self.plan)))
        self.plan = self.make_team(designers=1, builders=1)
        self.assertEqual(check((0, 249, 0, 999, 0, 249)), [])
