import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'
sys.path.insert(0, str(S))
import studio_team as T


class StudioTeamTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / 'studio'

    def _plan(self, **kw):
        kw.setdefault('data_version', 5023)
        kw.setdefault('size', (33, 24, 33))
        return T.make_plan('带弧厅与宽拱的两层小屋', self.out, **kw)

    def test_modes_headcount_and_budget(self):
        e = T.settings_for_mode('energy')
        self.assertEqual(e['headcount'], 1)
        self.assertEqual(e['subagents'], 0)
        self.assertFalse(e['fuse_role'])
        s = T.settings_for_mode('standard')
        self.assertIn(s['headcount'], (2, 3))
        self.assertTrue(s['independent_review'])
        for cap in range(1, 9):
            for mode in (*T.MODES, 'custom'):
                cfg = T.settings_for_mode(mode, maxAgents=cap)
                self.assertLessEqual(cfg['headcount'], cap)
        self.assertEqual(T.settings_for_mode('master', explicit_mode='energy', settings={'mode':'premium'})['subagents'], 0)
        p = T.settings_for_mode('premium')
        self.assertTrue(4 <= p['headcount'] <= 6)
        self.assertTrue(p['independent_review'])
        m = T.settings_for_mode('master')
        self.assertTrue(7 <= m['headcount'] <= 8)
        c = T.settings_for_mode('custom', settings={'maxAgents': 8})
        self.assertEqual(c['headcount'], 8)
        self.assertEqual(c['subagents'], 7)
        self.assertEqual(T.NATIVE_TOOLS, ['subagent', 'send_message', 'list_agents'])
        d = T.settings_for_mode('master', maxAgents=4)
        self.assertLessEqual(d['headcount'], 4)
        self.assertTrue(d['downgraded'])
        with self.assertRaisesRegex(ValueError, 'ask'):
            T.settings_for_mode('ask', settings={'mode': 'ask'})
        self.assertEqual(T.settings_for_mode('standard', settings={'mode': 'ask'},
                                             explicit_mode='premium')['mode'], 'premium')
        self.assertFalse(T.settings_for_mode('premium',
                                             settings={'independentReview': False})['independent_review'])

    def test_plan_staged_dispatch_and_opinion_files(self):
        plan = self._plan(mode='premium')
        T._store(self.out / '任务清单.json', plan)
        self.assertEqual(len(plan['roles']), 3)
        self.assertEqual(plan['integrator']['opinion_file'], '融合/融合意见.json')
        self.assertEqual(plan['reviewer']['opinion_file'], '评审/独立意见.json')
        owned = [f for r in plan['roles'] + [plan['integrator'], plan['reviewer']]
                 for f in r['owned_files']]
        self.assertEqual(len(owned), len(set(owned)))
        staged = T.staged_dispatch(plan)
        self.assertEqual(staged['sequence'],
                         ['design', 'preview', 'check', 'integrate', 'fuse', 'deliver', 'review'])
        self.assertEqual(len(staged['stages']['design']), 3)
        self.assertEqual(len(staged['stages']['integrate']), 1)
        self.assertEqual(len(staged['stages']['review']), 1)
        self.assertEqual({c['tool'] for calls in staged['stages'].values() for c in calls},
                         {'subagent'})
        self.assertIn('同机位', plan['integrator']['prompt'])
        self.assertIn('交付审查报告.json', plan['reviewer']['prompt'])

    def test_energy_has_zero_subagents(self):
        plan = self._plan(mode='energy', solo=True)
        self.assertEqual(plan['settings']['headcount'], 1)
        self.assertEqual(plan['roles'], [])
        self.assertIsNone(plan['integrator'])
        self.assertIsNone(plan['reviewer'])
        staged = T.staged_dispatch(plan)
        self.assertEqual(sum(len(v) for v in staged['stages'].values()), 0)
        T._store(self.out / '任务清单.json', plan)
        self.assertTrue(T.check_constraints(self.out)['ok'])

    def test_explicit_version_size_and_volume_guard(self):
        with self.assertRaises(TypeError):
            T.make_plan('x', self.out, size=(33, 24, 33))
        with self.assertRaises(TypeError):
            T.make_plan('x', self.out, data_version=5023)
        with self.assertRaisesRegex(ValueError, '草模'):
            T.check_volume((400, 500, 400))
        cmd = [sys.executable, '-B', str(S / 'studio_team.py'), 'plan', '--out', str(self.out),
               '--brief', 'x', '--mode', 'standard']
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf8')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--data-version', r.stderr)

    def _draft(self, role, blocks, *, version=5023, warnings=(), size=(33, 24, 33), extra=None):
        d = {'schema': T.SCHEMA_PROPOSAL, 'role': role, 'kind': 'draft',
             'slot': 'whole', 'direction': role, 'data_version': version,
             'size': list(size), 'warnings': list(warnings),
             'plan': {'brief': 'b', 'origin': '原创', 'revision': 'r1',
                      'buildings': [{'name': 'h', 'box': [1, 5, 1, 8, 1, 5], 'footprint_y': [1, 5]}],
                      'roofs': ['dark_oak_planks'], 'seeds': [[2, 2, 2]],
                      'targets': [[3, 2, 3]], 'portals': [[2, 3, 1, 2, 3, 1]],
                      'views': [[[16.5, 6.5, 1.5], [16.5, 7.0, 11.0]]]},
             'blocks': blocks,
             'files_written': [f'proposals/{role}.json', f'roles/{role}.md',
                               f'sketches/{role}_sketch.py']}
        if extra:
            d.update(extra)
        return d

    def _setup_design(self, mode='premium'):
        plan = self._plan(mode=mode, selection='auto')
        T._store(self.out / '任务清单.json', plan)
        for r in plan['roles']:
            if r['kind'] == 'short':
                T._store(self.out / 'proposals' / f"{r['role']}.json",
                         {'schema': T.SCHEMA_PROPOSAL, 'role': r['role'], 'kind': 'short',
                          'data_version': 5023, 'size': [33, 24, 33],
                          'files_written': [f"proposals/{r['role']}.json", f"roles/{r['role']}.md"]})
        return plan

    def _custom(self, integrators=2, reviewers=2, planners=0):
        team=dict(planners=planners,designers=2,integrators=integrators,reviewers=reviewers)
        plan=self._plan(mode='custom',settings={'customTeam':team,'maxAgents':8,'independentReview':False})
        self.assertEqual(plan['settings']['team'],team)
        T._store(self.out/'任务清单.json',plan)
        for n,role in enumerate(('architect','facade')):
            T._store(self.out/'proposals'/f'{role}.json',self._draft(role,[[1+n,1,1,'minecraft:stone']]))
        return plan

    def test_panel_dispatch_and_limits(self):
        plan=self._custom(planners=1)
        stages=T.staged_dispatch(plan)['stages']
        self.assertEqual([len(stages[s]) for s in ('design','integrate','review')],[3,2,2])
        self.assertEqual(len({c['args']['name'] for calls in stages.values() for c in calls}),7)
        for m in plan['integrators']+plan['reviewers']:
            self.assertEqual(m['prompt'].count(m['opinion_file']),4)
        team=plan['settings']['team']
        for invalid in (dict(team,integrators=4),dict(team,planners=True),dict(team,designers=1),dict(team,designers=-1)):
            with self.assertRaises(ValueError):T.settings_for_mode('custom',customTeam=invalid)
        with self.assertRaisesRegex(ValueError,'超过上限'):T.settings_for_mode('custom',customTeam=team,maxAgents=7)
        with self.assertRaisesRegex(ValueError,'分工表'):T.settings_for_mode('custom',customTeam=team,variants=3)
        solo=self._plan(mode='custom',customTeam={k:0 for k in team})
        self.assertEqual(solo['settings']['headcount'],1)
        self.assertEqual(T.dispatch_calls(solo),[])
        self.assertEqual(self._custom(0,0)['settings']['headcount'],3)

    def test_majority_and_tie_require_all_files(self):
        plan=self._custom(3,1)
        def vote(member,selection):
            path=member['opinion_file']
            T._store(self.out/path,dict(schema=T.SCHEMA_INTEGRATOR,choice='whole',select=selection,files_written=[path]))
        vote(plan['integrators'][0],'architect')
        vote(plan['integrators'][1],'facade')
        with self.assertRaisesRegex(ValueError,'融合意见-3'):T.fuse(self.out)
        vote(plan['integrators'][2],'facade')
        result=T.fuse(self.out)
        self.assertEqual(result['source_role'],'facade')
        self.assertEqual(len(result['integrator_votes']),3)
        self._custom(2,1)
        with self.assertRaisesRegex(ValueError,'未过半'):T.fuse(self.out)
        self.assertEqual(T.fuse(self.out,select='architect')['source_role'],'architect')

    def test_reviewers_must_all_approve_the_same_build(self):
        plan=self._custom(0,3)
        T.render_comparison(self.out);T.fuse(self.out)
        dest=self.out/'成品';dest.mkdir();lite=dest/'示例.litematic';lite.write_bytes(b'fixture')
        gate=dest/'交付审查报告.json';T._store(gate,dict(ok=True,sha256=T._sha256(lite)))
        evidence=dict(gate_ok=True,gate_sha256=T._sha256(gate),litematic_sha256=T._sha256(lite),
                      comparison_sha256=T._sha256(self.out/'方案对比.png'),fusion_sha256=T._sha256(self.out/'融合方案.json'))
        def write_review(i,verdict='pass',ev=evidence):
            path=plan['reviewers'][i]['opinion_file']
            T._store(self.out/path,dict(schema=T.SCHEMA_OPINION,files_written=[path],verdict=verdict,evidence=ev))
        write_review(0);write_review(1)
        self.assertNotEqual(T.review(self.out)['verdict'],'pass')
        write_review(2,'rework');self.assertNotEqual(T.review(self.out)['verdict'],'pass')
        write_review(2,ev=dict(evidence,gate_sha256='old'));self.assertNotEqual(T.review(self.out)['verdict'],'pass')
        write_review(2);self.assertEqual(T.review(self.out)['verdict'],'pass')

    def test_constraints_reject_stacking_and_self_score(self):
        plan = self._setup_design('standard')
        a = self._draft('architect', [[1, 1, 1, 'minecraft:stone']])
        T._store(self.out / 'proposals' / 'architect.json', a)
        self.assertTrue(T.check_constraints(self.out)['ok'])
        a2 = self._draft('architect', [[1, 1, 1, 'minecraft:stone']],
                         extra={'selection_score': 99})
        T._store(self.out / 'proposals' / 'architect.json', a2)
        chk = T.check_constraints(self.out)
        self.assertFalse(chk['ok'])
        self.assertIn('no_projection_stacking', [c['name'] for c in chk['checks'] if not c['ok']])

    def test_fuse_requires_integrator_opinion_and_objective_ranking(self):
        plan = self._setup_design('premium')
        a = self._draft('architect', [[1, 1, 1, 'minecraft:stone'], [2, 1, 1, 'minecraft:stone']])
        f = self._draft('facade', [[3, 1, 1, 'minecraft:oak_planks'], [3, 1, 1, 'minecraft:oak_planks'],
                                   [2, 1, 1, 'minecraft:glass']])
        for role, data in (('architect', a), ('facade', f)):
            T._store(self.out / 'proposals' / f'{role}.json', data)
        self.assertFalse(T.check_constraints(self.out)['ok'])  # duplicated input must be fixed before rendering
        f['blocks'] = [[2, 1, 1, 'minecraft:glass']]
        a['blocks'][1][3] = 'minecraft:oak_planks'
        T._store(self.out / 'proposals' / 'facade.json', f)
        T._store(self.out / 'proposals' / 'architect.json', a)
        T.render_comparison(self.out)
        self.assertTrue(T.check_constraints(self.out)['ok'])
        with self.assertRaisesRegex(ValueError, '融合/融合意见.json'):
            T.fuse(self.out)
        T._store(self.out / '融合' / '融合意见.json',
                 {'schema': T.SCHEMA_INTEGRATOR, 'choice': 'auto', 'select': None,
                  'parts': None, 'rationale': '依据同机位对比', 'conflicts': [],
                  'files_written': ['融合/融合意见.json']})
        res = T.fuse(self.out)
        self.assertEqual(res['source_role'], 'architect')  # 客观异常最少，非自评分
        self.assertEqual(res['integrator_opinion'], '融合/融合意见.json')
        manual = T.fuse(self.out, choice='whole', select='facade')
        self.assertTrue(manual['integrator_override'])
        self.assertEqual(manual['source_role'], 'facade')
        # 按部件冲突审查
        clash = T.fuse(self.out, choice='parts', parts={'a': 'architect', 'b': 'facade'})
        self.assertFalse(clash['ok'])
        self.assertEqual(clash['conflicts'][0]['type'], 'voxel_conflict')
        f['blocks'] = [[2,1,1,'minecraft:oak_planks'], [3,1,1,'minecraft:glass']]
        T._store(self.out / 'proposals' / 'facade.json', f)
        merged = T.fuse(self.out, parts={'main': 'architect', 'wing': 'facade'})
        self.assertEqual(len(merged['blocks']), 3)
        self.assertEqual(T.grid_from_design(merged).get(3,1,1), 'minecraft:glass')
        plan['settings']['selection'] = 'manual'
        T._store(self.out / '任务清单.json', plan)
        with self.assertRaisesRegex(ValueError, 'manual'):
            T.fuse(self.out)

    def test_review_reads_independent_opinion_after_gate(self):
        plan = self._setup_design('premium')
        T._store(self.out / 'proposals' / 'architect.json',
                 self._draft('architect', [[1, 1, 1, 'minecraft:stone']]))
        T._store(self.out / 'proposals' / 'facade.json',
                 self._draft('facade', [[2, 1, 1, 'minecraft:stone']]))
        T.render_comparison(self.out)
        self.assertTrue(T.check_constraints(self.out)['ok'])
        T._store(self.out / '融合' / '融合意见.json',
                 {'schema': T.SCHEMA_INTEGRATOR, 'choice': 'whole', 'select': 'architect'})
        T.fuse(self.out)
        (self.out / '成品').mkdir(exist_ok=True)
        lite = self.out / '成品' / '示例_1x1x1.litematic'
        lite.write_bytes(b'fake')
        gate_file = self.out / '成品' / '交付审查报告.json'
        T._store(gate_file, {'ok': True, 'sha256': T._sha256(lite)})
        gate = {'ok': True}
        # 缺少独立意见 → 不得假设通过
        self.assertEqual(T.review(self.out, gate_report=gate)['verdict'], 'rework')
        # 摘要不符 → 不得通过
        T._store(self.out / '评审' / '独立意见.json',
                 {'schema': T.SCHEMA_OPINION, 'verdict': 'pass',
                  'evidence': {'gate_ok': True, 'gate_sha256': 'wrong',
                               'litematic_sha256': T._sha256(lite)}})
        self.assertEqual(T.review(self.out, gate_report=gate)['verdict'], 'rework')
        # 真实读取成品闸门与摘要 → pass
        T._store(self.out / '评审' / '独立意见.json',
                 {'schema': T.SCHEMA_OPINION, 'verdict': 'pass',
                  'evidence': {'gate_ok': True, 'gate_sha256': T._sha256(gate_file),
                               'litematic_sha256': T._sha256(lite),
                               'comparison_sha256': T._load(self.out / '方案对比.json')['sheet_sha256'],
                               'fusion_sha256': T._sha256(self.out / '融合方案.json')}})
        self.assertEqual(T.review(self.out, gate_report=gate)['verdict'], 'pass')
        self.assertEqual(T.review(self.out)['verdict'], 'pass')
        (self.out / '方案对比.png').write_bytes(b'changed')
        self.assertNotEqual(T.review(self.out)['verdict'], 'pass')
        r1 = T.review(self.out, rework=True, gate_report={'ok': False})
        self.assertTrue(r1['rework_issued'])
        r2 = T.review(self.out, rework=True, gate_report={'ok': False})
        self.assertFalse(r2['rework_issued'])  # standard? premium retries=1 → 有限返工

    def test_cli_plan_dispatch_settings_file(self):
        settings = {'mode': 'ask', 'reuse': 'reuse', 'selection': 'manual',
                    'maxAgents': 8, 'retries': 0, 'independentReview': False}
        sf = self.out / 'ui.json'
        T._store(sf, settings)
        cmd = [sys.executable, '-B', str(S / 'studio_team.py'), 'plan', '--out', str(self.out),
               '--brief', '临水图书馆', '--mode', 'custom', '--data-version', '5023',
               '--size', '33,24,33', '--settings-file', str(sf)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf8')
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        cfg = T._load(self.out / '任务清单.json')['settings']
        self.assertEqual((cfg['reuse'], cfg['selection']), ('reuse','manual'))
        self.assertEqual(info['headcount'], 7)  # independentReview=false 少一个评审角色
        self.assertEqual(info['subagents'], 6)
        staged = json.loads((self.out / '派发指令.json').read_text(encoding='utf8'))
        self.assertEqual(staged['native_tools'], ['subagent', 'send_message', 'list_agents'])
        self.assertEqual(len(staged['stages']['integrate']), 1)
        self.assertEqual(len(staged['stages']['review']), 0)
        c = T.settings_for_mode('custom', settings={'maxAgents': 8})
        self.assertEqual(c['headcount'], 8)
        r2 = subprocess.run([sys.executable, '-B', str(S / 'studio_team.py'), 'dispatch',
                             '--out', str(self.out), '--stage', 'integrate'],
                            capture_output=True, text=True, encoding='utf8')
        self.assertEqual(json.loads(r2.stdout)['calls'], 1)
        self.assertLess(len(r.stdout), 200)  # CLI 输出简短

    def test_demo_simulated_roles_gate_and_fusion_drives_final_build(self):
        res = T.run_demo(self.out / 'auto', gate=True)
        self.assertTrue(res['ok'], res)
        self.assertTrue(res['simulated_roles'])
        self.assertEqual(res['headcount'], 8)
        self.assertIn(res['selected'], ('architect', 'facade', 'interior', 'landscape'))
        self.assertTrue(res['gate_ok'])
        self.assertEqual(res['review_verdict'], 'pass')
        self.assertTrue(json.loads((self.out / 'auto' / '融合' / '融合意见.json')
                                   .read_text(encoding='utf8'))['simulated'])
        self.assertTrue(json.loads((self.out / 'auto' / '评审' / '独立意见.json')
                                   .read_text(encoding='utf8'))['simulated'])
        comp = json.loads((self.out / 'auto' / '方案对比.json').read_text(encoding='utf8'))
        self.assertEqual(len([e for e in comp['entries'] if e['kind'] == 'draft']), 4)
        self.assertEqual(len({e['sha256'] for e in comp['entries'] if e['kind'] == 'draft'}), 4)

        alternate = 'architect' if res['selected'] == 'facade' else 'facade'
        other = T.run_demo(self.out / 'facade', gate=True, choice='whole', select=alternate)
        self.assertTrue(other['ok'], other)
        self.assertEqual(other['selected'], alternate)
        self.assertTrue(other['gate_ok'])
        h = lambda d: hashlib.sha256(next((self.out / d).rglob('*.litematic')).read_bytes()).hexdigest()
        self.assertNotEqual(h('auto'), h('facade'))


if __name__ == '__main__':
    unittest.main()
