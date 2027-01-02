"""Deterministic v1.4 fusion checkpoints, voting, handoff and competition tests."""
import contextlib
import io
from pathlib import Path
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
import studio_fusion as F
import studio_team as T
import studio_budget as B
from studio_policy import normalize_management

TEAM = dict(zip(B.ROLE_KEYS, (1, 1, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1)))


class FusionProtocol(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name).resolve()

    def fixture(self, **changes):
        opts = dict(maxAgents=8, projectLimit=30, customTeam=TEAM,
                    autoBatch=True, tokenBudget=0,
                    roleModels={'integrators': {'provider': 'test', 'model': 'fusion-model'}})
        plan = T.make_plan('测试住宅', self.out, mode='custom', settings=opts,
                           size=[33, 24, 33], data_version=5023)
        mgmt = dict(normalize_management(), fusionScopes=list(F.FUSION_SCOPES),
                    fusionMode='auto', fusionPhases=['prepare', 'build', 'review'],
                    collaboration=dict(F.DEFAULT_COLLABORATION, builders='compete'))
        mgmt.update(changes)
        plan['settings']['management'] = mgmt
        plan['settings']['fusionPhases'] = list(F.PHASES)
        T._store(self.out / '任务清单.json', plan)
        state = dict(plan=T._sha256(self.out / '任务清单.json'), spent=0,
                     reserved=6000, pending=[], waves=0)
        return plan, state

    def reports(self, plan, phase, jobs=None):
        scopes = set(jobs or F.PHASE_SCOPES[phase])
        members = F._phase_members(plan, phase, scopes)
        for m in members:
            path = self.out / T._safe_rel(m['owned_files'][0])
            path.parent.mkdir(parents=True, exist_ok=True)
            data = dict(schema=T.SCHEMA_PROPOSAL, role=m['role'], kind=m.get('kind', 'short'),
                        size=plan['size'], data_version=plan['data_version'],
                        notes='fixture', files_written=[m['owned_files'][0]])
            if m.get('kind') == 'build':
                data = dict(role=m['role'], blocks=[[0, 0, 0, 'minecraft:stone']], notes='fixture')
            if m.get('kind') == 'review':
                data = dict(schema=T.SCHEMA_OPINION, verdict='pass', issues=[], evidence={},
                            files_written=[m['owned_files'][0]])
            T._store(path, data)
        return F._sources(self.out, plan, phase, scopes)

    def opinion(self, plan, phase, role, digest, decision='adopt', **extra):
        rel = F._report_rel(phase, role)
        data = dict(schema=F.SCHEMA_FUSION_REPORT, phase=phase, role=role,
                    source_sha256=digest, sources=sorted(digest), decision=decision,
                    select=None, winner=None, rules=['统一采用石质基座'],
                    issues=[], rework=[], files_written=[rel])
        data.update(extra)
        T._store(self.out / rel, data)
        return data

    def test_phase_gating_and_budget_capacity(self):
        plan, state = self.fixture()
        self.assertIsNone(F.checkpoint(self.out, plan, state, 'design', 4, 6000))
        self.assertIsNone(F.checkpoint(self.out, plan, state, 'prepare', 4, 6000))
        digest = self.reports(plan, 'prepare')
        self.assertEqual(len(digest), 2)
        self.assertEqual(F.checkpoint(self.out, plan, state, 'prepare', 0, 6000)['status'], 'capacity')
        plan['settings']['autoBatch'] = False
        cap = F.checkpoint(self.out, plan, state, 'prepare', 1, 6000)
        self.assertEqual(cap['status'], 'capacity')
        plan['settings']['autoBatch'] = True
        plan['settings']['tokenBudget'] = 9000
        self.assertEqual(F.checkpoint(self.out, plan, state, 'prepare', 4, 6000)['status'], 'budget')
        plan['settings']['tokenBudget'] = 0
        result = F.checkpoint(self.out, plan, state, 'prepare', 4, 6000)
        self.assertEqual(result['status'], 'dispatch')
        self.assertEqual(result['stage'], 'fusion-prepare')
        self.assertEqual(result['count'], 2)
        self.assertEqual(state['waves'], 1)
        self.assertEqual(state['reserved'], 6000 + 8000)
        for call in result['calls']:
            self.assertEqual(call['tool'], 'subagent')
            self.assertEqual(call['job'], 'integrators')
            self.assertEqual(call['args']['model'], 'fusion-model')
        self.assertEqual(F.checkpoint(self.out, plan, state, 'prepare', 4, state['reserved'])['status'], 'waiting')

    def test_consensus_spec_augment_and_reuse(self):
        plan, state = self.fixture()
        digest = self.reports(plan, 'prepare')
        result = F.checkpoint(self.out, plan, state, 'prepare', 4, 6000)
        agents = F._integrators(plan)
        for m in agents:
            self.opinion(plan, 'prepare', m['role'], digest, decision='merge', select='planners')
        fused = F.checkpoint(self.out, plan, state, 'prepare', 4, 6000)
        self.assertEqual(fused['status'], 'fused')
        self.assertEqual(fused['decision']['decision'], 'merge')
        spec = T._load(self.out / '设计规范.json')
        self.assertEqual(spec['schema'], F.SCHEMA_SPEC)
        self.assertIn('统一采用石质基座', spec['rules'])
        self.assertIsNone(F.checkpoint(self.out, plan, state, 'prepare', 4, 6000))

        # 首轮登记 subagent，复用面板下后续阶段同席位 send_message 且不重选模型
        fresh = {}
        first = F.route_design(plan, fresh, T.dispatch_calls(plan, stage='integrate'))
        self.assertTrue(all(c['tool'] == 'subagent' for c in first))
        self.assertEqual(first[0]['args']['model'], 'fusion-model')
        design_calls = T.dispatch_calls(plan, stage='integrate')
        routed = F.route_design(plan, state, design_calls)
        self.assertTrue(all(c['tool'] == 'send_message' for c in routed))
        reused = F.route_design(plan, state, design_calls)
        self.assertTrue(all(c['tool'] == 'send_message' for c in reused))
        for call in reused:
            self.assertNotIn('model', call['args'])
            self.assertNotIn('provider', call['args'])
            self.assertIn('统一采用石质基座', call['args']['message'])

        before = json.dumps(plan, sort_keys=True, ensure_ascii=False)
        build_calls = T.dispatch_calls(plan, stage='build')
        enhanced = F.augment(self.out, plan, state, 'build', build_calls)
        self.assertEqual(json.dumps(plan, sort_keys=True, ensure_ascii=False), before)
        self.assertTrue(all('统一采用石质基座' in c['args']['prompt'] for c in enhanced))
        self.assertIn('竞争择优', enhanced[0]['args']['prompt'])

        # 源报告变化必须重新生成
        path = self.out / 'proposals/planners.json'
        data = T._load(path)
        T._store(path, dict(data, notes='changed'))
        again = F.checkpoint(self.out, plan, state, 'prepare', 4, 6000)
        self.assertEqual(again['status'], 'dispatch')
        self.assertTrue(all(c['tool'] == 'send_message' for c in again['calls']))

    def test_conflict_veto_and_manual_resolution(self):
        plan, state = self.fixture()
        digest = self.reports(plan, 'build')
        dispatch = F.checkpoint(self.out, plan, state, 'build', 4, 6000)
        self.assertEqual(dispatch['status'], 'dispatch')
        agents = F._integrators(plan)
        self.opinion(plan, 'build', agents[0]['role'], digest, decision='adopt', select='builders')
        self.opinion(plan, 'build', agents[1]['role'], digest, decision='adopt', select='roofers')
        conflict = F.checkpoint(self.out, plan, state, 'build', 4, 6000)
        self.assertEqual(conflict['status'], 'conflict')
        self.assertTrue(conflict['ask_user'])
        self.assertIn('resolve', conflict['cli'])
        # 一票 rework 否决不能被多数 adopt 吞掉
        self.opinion(plan, 'build', agents[1]['role'], digest, decision='rework',
                     issues=['楼梯净空不足'])
        veto = F.checkpoint(self.out, plan, state, 'build', 4, 6000)
        self.assertEqual(veto['status'], 'conflict')
        self.assertTrue(any('楼梯净空不足' in v for v in veto['vetoes']))
        # CLI 人工裁决明确胜者
        with contextlib.redirect_stdout(io.StringIO()):
            code = F.main(['resolve', '--out', str(self.out), '--phase', 'build',
                           '--select', 'builders', '--decision', 'adopt', '--note', '主管裁定'])
        self.assertEqual(code, 0)
        self.assertEqual(F.checkpoint(self.out, plan, state, 'build', 4, 6000)['status'], 'fused')
        self.assertEqual([m['role'] for m in F.selected_builders(self.out, plan)],
                         ['builders', 'roofers', 'interiors', 'landscape', 'decorators'])

    def test_review_summary_never_changes_verdict(self):
        plan, state = self.fixture()
        self.reports(plan, 'review')
        record = {'schema': T.SCHEMA_REVIEW, 'verdict': 'rework', 'issues': ['R6']}
        history = [{'schema': T.SCHEMA_REVIEW, 'verdict': 'pass', 'issues': []}, record]
        T._store(self.out / '评审记录.json', history)
        digest = F._sources(self.out, plan, 'review', set(F.PHASE_SCOPES['review']))
        T._store(self.out / '评审记录.json', history + [record])
        self.assertEqual(F._sources(self.out, plan, 'review', set(F.PHASE_SCOPES['review'])), digest)
        agents = F._integrators(plan)
        self.opinion(plan, 'review', agents[0]['role'], digest, decision='adopt')
        self.opinion(plan, 'review', agents[1]['role'], digest, decision='rework',
                     issues=['交付审查闸门未过'], rework=[{'role': 'structural', 'reason': '承重'}])
        result = F.checkpoint(self.out, plan, state, 'review', 4, 6000)
        self.assertEqual(result['status'], 'conflict')
        self.assertTrue(any('交付审查闸门未过' in v for v in result['vetoes']))
        self.assertEqual(result['review_verdict'], 'rework')
        self.assertFalse(result['allow_pass'])
        self.assertEqual(T._load(self.out / '评审记录.json'), history + [record])

    def test_reuse_false_uses_separate_names_and_competition_without_integrators(self):
        plan, state = self.fixture(reusePanel=False)
        digest = self.reports(plan, 'prepare')
        result = F.checkpoint(self.out, plan, state, 'prepare', 4, 6000)
        self.assertTrue(all(c['tool'] == 'subagent' for c in result['calls']))
        self.assertTrue(all('-prepare' in c['args']['name'] for c in result['calls']))

        plan['integrators'] = []
        plan['integrator'] = None
        digest = self.reports(plan, 'build')
        with self.assertRaises(ValueError):
            F.selected_builders(self.out, plan)
        with contextlib.redirect_stdout(io.StringIO()):
            F.main(['resolve', '--out', str(self.out), '--phase', 'build',
                    '--winner', 'builders', '--decision', 'adopt'])
        self.assertEqual([m['role'] for m in F.selected_builders(self.out, plan)],
                         ['builders', 'roofers', 'interiors', 'landscape', 'decorators'])
        self.assertEqual(F.checkpoint(self.out, plan, state, 'build', 4, 6000), None)

    def test_default_auto_conflicts_and_collaboration_defaults(self):
        for mode in ('auto', 'conflicts'):
            with self.subTest(mode=mode):
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                out = Path(temp.name).resolve()
                old = self.out
                self.out = out
                plan, state = self.fixture(
                    fusionMode=mode, fusionPhases=None,
                    collaboration={})
                plan['settings']['management'].pop('fusionPhases', None)
                T._store(out / '任务清单.json', plan)
                self.assertEqual(F._management(plan)['collaboration']['builders'], 'split')
                self.assertEqual(F._management(plan)['collaboration']['designers'], 'compete')
                self.assertIsNone(F.checkpoint(out, plan, state, 'build', 4, 6000))
                self.reports(plan, 'build', jobs={'builders'})
                self.assertEqual(len(F._phase_members(plan, 'build', {'builders'})), 2)
                self.assertEqual(F.checkpoint(out, plan, state, 'build', 4, 6000)['status'], 'dispatch')
                self.out = old

    def test_batched_votes_do_not_conflict_before_all_opinions(self):
        team = dict(TEAM, integrators=4)
        opts = dict(maxAgents=8, projectLimit=30, customTeam=team, autoBatch=True, tokenBudget=0)
        plan = T.make_plan('测试住宅', self.out, mode='custom', settings=opts,
                           size=[33, 24, 33], data_version=5023)
        mgmt = dict(normalize_management(), fusionScopes=list(F.FUSION_SCOPES),
                    fusionMode='auto', fusionPhases=['build'])
        plan['settings']['management'] = mgmt
        T._store(self.out / '任务清单.json', plan)
        state = dict(plan=T._sha256(self.out / '任务清单.json'), spent=0,
                     reserved=6000, pending=[], waves=0)
        digest = self.reports(plan, 'build')
        first = F.checkpoint(self.out, plan, state, 'build', 2, 6000)
        self.assertEqual(first['status'], 'dispatch')
        self.assertEqual(first['count'], 2)
        agents = F._integrators(plan)
        self.opinion(plan, 'build', agents[0]['role'], digest, decision='adopt', select='builders')
        self.opinion(plan, 'build', agents[1]['role'], digest, decision='adopt', select='roofers')
        second = F.checkpoint(self.out, plan, state, 'build', 2, state['reserved'])
        self.assertEqual(second['status'], 'dispatch')
        self.assertEqual(second['count'], 2)
        self.assertEqual(F.checkpoint(self.out, plan, state, 'build', 2, state['reserved'])['status'],'waiting')
        for m in agents[2:]:
            self.opinion(plan, 'build', m['role'], digest, decision='adopt', select='builders')
        self.assertEqual(F.checkpoint(self.out, plan, state, 'build', 4, 6000)['status'], 'fused')

    def test_cross_phase_continuation_with_same_state(self):
        plan, state = self.fixture()
        agents = F._integrators(plan)
        charged = 6000
        for phase in ('prepare', 'build', 'review'):
            digest = self.reports(plan, phase)
            result = F.checkpoint(self.out, plan, state, phase, 4, charged)
            self.assertEqual(result['status'], 'dispatch')
            self.assertEqual(result['count'], len(agents))
            for call in result['calls']:
                self.assertEqual(call['tool'], 'subagent' if phase == 'prepare' else 'send_message')
                if phase == 'prepare':
                    self.assertEqual(call['args']['model'], 'fusion-model')
                else:
                    self.assertNotIn('model', call['args'])
            for m in agents:
                self.opinion(plan, phase, m['role'], digest, decision='merge',
                             rules=[f'{phase} 统一规范'])
            self.assertEqual(F.checkpoint(self.out, plan, state, phase, 4, charged)['status'],
                             'fused')
            charged = state['reserved']
        self.assertEqual(state['waves'], 3)
        self.assertEqual(state['reserved'], 6000 + 3 * len(agents) * F.FUSION_RATE)
        self.assertEqual(set(state['fusion'][p]['status'] for p in ('prepare', 'build', 'review')),
                         {'fused'})
        spec = T._load(self.out / '设计规范.json')
        self.assertEqual(len(spec['decisions']), 3)
        self.assertIn('prepare 统一规范', spec['rules'])
        self.assertIn('review 统一规范', spec['rules'])

    def test_multiple_competition_jobs_require_one_winner_each(self):
        team = dict(TEAM, builders=2, roofers=2)
        opts = dict(maxAgents=8, projectLimit=30, customTeam=team, autoBatch=True, tokenBudget=0)
        plan = T.make_plan('测试住宅', self.out, mode='custom', settings=opts,
                           size=[33, 24, 33], data_version=5023)
        mgmt = dict(normalize_management(), fusionScopes=list(F.FUSION_SCOPES),
                    fusionMode='auto', fusionPhases=['build'],
                    collaboration={'builders': 'compete', 'roofers': 'compete'})
        plan['settings']['management'] = mgmt
        T._store(self.out / '任务清单.json', plan)
        self.reports(plan, 'build')
        with contextlib.redirect_stdout(io.StringIO()):
            F.main(['resolve', '--out', str(self.out), '--phase', 'build',
                    '--winner', 'builders', '--decision', 'adopt'])
        with self.assertRaises(ValueError):
            F.selected_builders(self.out, plan)
        with contextlib.redirect_stdout(io.StringIO()):
            F.main(['resolve', '--out', str(self.out), '--phase', 'build',
                    '--winner', 'builders,roofers', '--decision', 'adopt'])
        self.assertEqual([m['role'] for m in F.selected_builders(self.out, plan)],
                         ['builders', 'roofers', 'interiors', 'landscape', 'decorators'])


if __name__ == '__main__':
    unittest.main()
