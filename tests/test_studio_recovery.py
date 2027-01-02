"""Quota recovery tests with local fixture members, never a real model call."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/mc-structure-builder/scripts'))
import example_house
import studio_recovery as recovery
import studio_run as run
import studio_team as team

CAT = dict(available=True, models=[
    {'provider': 'fixture', 'model': 'alpha'},
    {'provider': 'fixture', 'model': 'beta'},
])


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve()
        self.counts = dict(designers=2, integrators=1, builders=2, roofers=1, landscape=1,
                           structural=1, artistic=1, access=1, reviewers=1)
        self.plan = team.make_plan('住宅与园林', self.out, mode='custom',
                                   settings=dict(projectLimit=20, maxAgents=6,
                                                 customTeam=self.counts, scheduling='dependencies'),
                                   size=[33, 24, 33], data_version=5023)
        team._store(self.out/'任务清单.json', self.plan)
        team.roster(self.out, self.plan, team.roster(self.out, self.plan)['digest'])
        _, self.meta = example_house.scene()
        self.blocks = [[int(x), int(y), int(z), 'minecraft:stone']
                       for y, x, z in zip(*_.blocks.nonzero())]
        self.part = {r['role']: self.blocks.pop() for r in self.plan['builders']}

    def proposal(self, member):
        data = dict(schema=team.SCHEMA_PROPOSAL, role=member['role'], kind=member['kind'],
                    size=self.plan['size'], data_version=5023, notes='已交付',
                    plan=self.meta, blocks=self.blocks,
                    files_written=member['owned_files'])
        team._store(self.out/member['owned_files'][0], data)

    def build_file(self, role, state='stone'):
        team._store(self.out/f'施工/{role}.json', dict(role=role,
                    blocks=[self.part[role][:3]+[f'minecraft:{state}']], notes='本席施工'))

    def finish_builds(self, *skip):
        for member in self.plan['builders']:
            if member['role'] not in skip:
                self.build_file(member['role'])

    def start_build(self, completed=None):
        for m in self.plan['roles']:
            self.proposal(m)
        result = run.next_batch(self.out, limit=6, running=1)
        self.assertEqual(result['status'], 'preview')
        for m in self.plan['integrators']:
            team._store(self.out/m['opinion_file'], dict(schema=team.SCHEMA_INTEGRATOR,
                        choice='whole', select='designers', files_written=[m['opinion_file']]))
        self.assertEqual(run.next_batch(self.out, limit=6, running=1)['status'], 'fuse')
        team.fuse(self.out)
        result = run.next_batch(self.out, limit=6, running=1)
        self.assertEqual(result['stage'], 'build')
        if completed:
            self.build_file(completed)

    def takeover(self, role, kind='subagent', **options):
        preview = recovery.prepare(self.out, role, kind, **options)
        self.assertEqual(preview['status'], 'confirmation_required')
        recovery.activate(self.out, role, preview['digest'], confirmed=True, kind=kind, **options)
        return run.next_batch(self.out, limit=6, running=1, models=options.get('models'))

    def test_quota_pause_new_identity_and_resume_preserves_other_work(self):
        self.start_build('builders')
        self.finish_builds('builders-2')
        other = (self.out/'施工/builders.json').read_bytes()
        before = team._load(self.out/'派发进度.json')
        result = recovery.record(self.out, 'builders-2', 'insufficient_quota',
                                 stopped=True, agent_state='failed')
        self.assertEqual(result['category'], 'exhausted')
        self.assertEqual(recovery.record(self.out, 'builders-2', 'insufficient_quota',
                                         stopped=True, agent_state='failed')['attempt'], 2)
        self.assertEqual(run.next_batch(self.out, limit=6, running=1)['status'], 'recovery_required')
        route = dict(roleModels={'builders': {'provider': 'fixture', 'model': 'beta'}},
                     reason='原模型额度耗尽，改用仍获授权的备用模型')
        result = self.takeover('builders-2', routing=route, models=CAT)
        self.assertEqual(result['status'], 'handoff')
        self.assertEqual(result['calls'][0]['args']['name'], 'mc-builders-2-recovery-2')
        self.assertEqual(result['calls'][0]['args']['model'], 'beta')
        self.assertNotEqual(result['calls'][0]['args']['name'], 'mc-builders-2')
        self.assertEqual((self.out/'施工/builders.json').read_bytes(), other)
        current = team._load(self.out/'派发进度.json')
        self.assertEqual(current['reserved'], before['reserved'] + 6000)
        self.assertEqual(current['reservations']['builders-2'], 6000)
        self.assertGreaterEqual(current['reserved'], current['spent'])
        self.build_file('builders-2')
        self.assertIn(run.next_batch(self.out, limit=6, running=1)['status'], ('assemble', 'deliver'))
        self.assertEqual((self.out/'施工/builders.json').read_bytes(), other)
        snapshot = recovery.status(self.out)
        self.assertIn('builders-2-recovery-2', str(snapshot))

    def test_lead_takeover_cannot_fake_review_and_only_finishes_missing_work(self):
        self.start_build('builders-2')
        self.finish_builds('builders')
        with self.assertRaises(ValueError):recovery.prepare(self.out, 'structural', 'lead')
        recovery.record(self.out, 'builders', 'balance depleted',
                        stopped=True, agent_state='inactive')
        result = self.takeover('builders', 'lead')
        self.assertEqual(result['status'], 'lead_resume')
        with self.assertRaises(ValueError):recovery.complete_lead(self.out, 'builders')
        self.build_file('builders')
        self.assertEqual(recovery.complete_lead(self.out, 'builders')['status'], 'lead_completed')
        result = run.next_batch(self.out, limit=6, running=1)
        self.assertEqual(result['status'], 'assemble')
        run.assemble(self.out)

    def test_transient_is_bounded_and_budget_is_not_reset(self):
        self.start_build('builders-2')
        self.assertEqual(recovery.classify('network timeout'), 'transient')
        for _ in range(3):
            recovery.record(self.out, 'builders', 'network timeout',
                            stopped=True, agent_state='failed')
        self.assertEqual(team._load(self.out/'派发进度.json')['recovery']['builders']['category'], 'exhausted')
        with self.assertRaises(ValueError):recovery.prepare(self.out, 'builders', 'retry')

    def test_quota_change_requires_confirmation_and_authorized_route(self):
        self.start_build('builders-2')
        recovery.record(self.out, 'builders', '积分不足',
                        stopped=True, agent_state='not_started')
        with self.assertRaisesRegex(ValueError, '替代路由'):
            recovery.prepare(self.out, 'builders', 'subagent')
        route = dict(roleModels={'builders': {'provider': 'authorized', 'model': 'b'}}, reason='仅接任缺失工作')
        preview = recovery.prepare(self.out, 'builders', 'subagent', routing=route,
                                   models=dict(available=True, models=[{'provider':'authorized','model':'b'}]))
        self.assertEqual(preview['route'], {'provider':'authorized','model':'b'})
        with self.assertRaises(ValueError):
            recovery.activate(self.out, 'builders', 'changed', confirmed=True,
                              routing=route, models=dict(available=True, models=[{'provider':'authorized','model':'b'}]))
        self.assertFalse(team._load(self.out/'派发进度.json').get('transfers'))
        with self.assertRaises(ValueError):
            recovery.prepare(self.out, 'builders', 'subagent', routing=route,
                             models=dict(available=True, models=[]))

    def test_quarantine_preserves_original_and_checkpoint_survives_reopen(self):
        self.start_build('builders-2')
        path = self.out/'施工/builders.json'
        path.write_text('{bad json', encoding='utf8')
        recovery.record(self.out, 'builders', '文件损坏', stopped=True, agent_state='failed')
        with self.assertRaisesRegex(ValueError, '隔离'):
            recovery.prepare(self.out, 'builders')
        quarantined = recovery.quarantine(self.out, 'builders')
        preserved = quarantined['preserved']
        self.assertTrue((self.out/preserved).is_file())
        checkpoint = recovery.status(self.out)
        self.assertTrue(any(r['role']=='builders' and '损坏' not in r['status'] for r in checkpoint['members']))
        self.assertEqual(checkpoint['next']['status'], 'recovery_required')
        self.assertEqual(checkpoint['plan'], team._sha256(self.out/'任务清单.json'))
        self.assertIn('builders', checkpoint['counts']['stopped'])
        result = self.takeover('builders')
        self.assertEqual(result['calls'][0]['role'], 'builders')
        self.assertEqual(result['stage'], 'build')
        self.assertTrue((self.out/preserved).is_file())

    def test_replacement_never_reuses_failed_fusion_or_design_session(self):
        state = dict(recovery={'integrators': dict(category='exhausted', stopped=True, attempt=1,
                                                    stage='fusion-build')},
                     fusion={'first': {'integrators': {'tool': 'subagent', 'agent': 'mc-integrators'}}},
                     lastCalls={'integrators': {'tool': 'subagent', 'args': {'name': 'mc-integrators'}}})
        call, stage = recovery._call(self.out, self.plan, state, 'integrators', 'subagent')
        self.assertEqual(stage, 'fusion-build')
        self.assertEqual(call['tool'], 'subagent')
        self.assertEqual(call['args']['name'], 'mc-integrators-recovery-1')
        self.plan['settings']['roleModels'] = {
            'integrators': {'provider': 'fixture', 'model': 'alpha'}}
        call, stage = recovery._call(self.out, self.plan, state, 'integrators', 'subagent')
        self.assertEqual(call['args']['model'], 'alpha')
        state = dict(recovery={'designers': dict(category='exhausted', stopped=True, attempt=1,
                                                 stage='design')},
                     designArchives=['round-1'],
                     designRound=dict(number=2, action='redo', targets=['designers'], sources=[],
                                     note='改变整体布局', reuse=['designers'],
                                      quality={'designers': 'quick', 'designers-2': 'quick'}),
                     lastCalls={'designers': {'tool': 'subagent', 'args': {'name': 'mc-designers'}}})
        call, stage = recovery._call(self.out, self.plan, state, 'designers', 'subagent')
        self.assertEqual(stage, 'design')
        self.assertEqual(call['tool'], 'subagent')
        self.assertEqual(call['args']['name'], 'mc-designers-recovery-1')
        self.assertIn('改变整体布局', call['args']['prompt'])

    def test_unknown_pending_cannot_be_declared_stopped(self):
        self.start_build()
        with self.assertRaises(ValueError):recovery.prepare(self.out, 'builders-2', 'lead')
        self.assertEqual(run.next_batch(self.out, limit=6, running=1)['status'], 'waiting')

    def test_undispatched_role_and_stale_confirmation_are_rejected(self):
        with self.assertRaises(ValueError):
            recovery.record(self.out, 'builders', '额度不足', stopped=True, agent_state='failed')
        self.start_build('builders-2')
        self.finish_builds('builders', 'roofers')
        recovery.record(self.out, 'roofers', '额度不足', stopped=True, agent_state='failed')
        route = dict(roleModels={'roofers': {'provider': 'fixture', 'model': 'beta'}},
                     reason='原模型额度不足，改用已授权备用模型')
        preview = recovery.prepare(self.out, 'roofers', routing=route, models=CAT)
        recovery.record(self.out, 'roofers', '再次失败', stopped=True, agent_state='failed')
        with self.assertRaises(ValueError):
            recovery.activate(self.out, 'roofers', preview['digest'], confirmed=True,
                              routing=route, models=CAT)

    def test_retry_reuses_the_real_stopped_member_without_changing_model(self):
        self.start_build('builders-2')
        self.finish_builds('builders', 'roofers')
        recovery.record(self.out, 'roofers', 'network timeout', stopped=True, agent_state='inactive')
        state = team._load(self.out/'派发进度.json')
        state['recovery']['roofers']['nextAttempt'] = None
        team._store(self.out/'派发进度.json', state)
        preview = recovery.prepare(self.out, 'roofers', 'retry')
        self.assertEqual(preview['kind'], 'retry')
        recovery.activate(self.out, 'roofers', preview['digest'], confirmed=True, kind='retry')
        result = run.next_batch(self.out, limit=6, running=1)
        self.assertEqual(result['calls'][0]['tool'], 'send_message')
        self.assertEqual(result['calls'][0]['args']['agent'], 'mc-roofers')
        self.assertNotIn('model', result['calls'][0]['args'])

    def test_transient_retries_are_bounded_and_turn_into_exhausted(self):
        self.start_build('builders-2')
        self.finish_builds('builders', 'roofers')
        for _ in range(2):
            result = recovery.record(self.out, 'roofers', 'network timeout',
                                     stopped=True, agent_state='failed')
            self.assertEqual(result['category'], 'transient')
            state = team._load(self.out/'派发进度.json')
            self.assertTrue(state['recovery']['roofers']['nextAttempt'])
            state['recovery']['roofers']['nextAttempt'] = None
            team._store(self.out/'派发进度.json', state)
        result = recovery.record(self.out, 'roofers', 'network timeout',
                                 stopped=True, agent_state='failed')
        self.assertEqual(result['category'], 'exhausted')
        state = team._load(self.out/'派发进度.json')
        self.assertIsNone(state['recovery']['roofers']['nextAttempt'])
        blocked = recovery.status(self.out)['next']
        self.assertEqual(blocked['status'], 'recovery_required')
        self.assertNotIn('preview_retry', blocked['options'])
        with self.assertRaisesRegex(ValueError, '不能盲目重试'):
            recovery.prepare(self.out, 'roofers', 'retry')

    def test_budget_is_checked_again_before_handoff(self):
        self.plan = team.make_plan('住宅与园林', self.out, mode='custom',
                                   settings=dict(projectLimit=20, maxAgents=6, tokenBudget=50000,
                                                 customTeam=self.counts, scheduling='dependencies'),
                                   size=[33, 24, 33], data_version=5023)
        team._store(self.out/'任务清单.json', self.plan)
        team.roster(self.out, self.plan, team.roster(self.out, self.plan)['digest'])
        self.start_build('builders-2')
        self.finish_builds('builders', 'roofers')
        state = team._load(self.out/'派发进度.json')
        state['reserved'] = 48000
        team._store(self.out/'派发进度.json', state)
        recovery.record(self.out, 'roofers', '额度不足', stopped=True, agent_state='failed')
        route = dict(roleModels={'roofers': {'provider': 'fixture', 'model': 'beta'}},
                     reason='原模型额度不足，改用已授权备用模型')
        with self.assertRaisesRegex(ValueError, '预算'):
            recovery.prepare(self.out, 'roofers', routing=route, models=CAT)

    def test_all_subagents_unavailable_returns_checkpoint_without_writing_progress(self):
        result = run.next_batch(self.out, limit=6, running=1, delegation=False)
        self.assertEqual(result['status'], 'unavailable')
        self.assertEqual(result['options'], ['lead_takeover', 'pause'])
        self.assertEqual(result['checkpoint']['completed'], 0)
        self.assertFalse((self.out/'派发进度.json').exists())

    def test_project_outage_offers_one_lead_decision_and_never_fakes_review(self):
        result = recovery.mark_unavailable(self.out, '子智能体提供方不可用')
        self.assertEqual(result['status'], 'project_unavailable')
        self.assertEqual(recovery.status(self.out)['next']['status'], 'recovery_required')
        preview = recovery.lead_plan(self.out)
        self.assertEqual(preview['status'], 'confirmation_required')
        self.assertNotIn('integrators', preview['roles'])
        self.assertNotIn('reviewers', preview['roles'])
        with self.assertRaises(ValueError):
            recovery.activate_lead(self.out, 'stale', confirmed=True)
        recovery.activate_lead(self.out, preview['digest'], confirmed=True)
        result = run.next_batch(self.out, limit=6, running=1)
        self.assertEqual(result['status'], 'lead_resume')
        for _ in range(20):
            checkpoint = recovery.status(self.out)
            if checkpoint['next']['status'] == 'continue':
                break
            self.assertEqual(checkpoint['next']['status'], 'lead_resume')
            role = checkpoint['next']['role']
            member = next(m for m in self.plan['roles'] + self.plan['builders'] if m['role'] == role)
            if member['kind'] == 'build':
                self.build_file(role)
            else:
                self.proposal(member)
            self.assertEqual(recovery.complete_lead(self.out, role)['status'], 'lead_completed')
        else:
            self.fail('主管接管没有在有限步骤内收束')
        checkpoint = recovery.status(self.out)
        self.assertEqual(checkpoint['next']['status'], 'continue')
        transfers = team._load(self.out/'派发进度.json').get('transfers', {})
        self.assertNotIn('integrators', transfers)
        self.assertNotIn('reviewers', transfers)

    def test_project_outage_clears_when_delegation_returns_and_seat_logic_resumes(self):
        self.start_build('builders-2')
        self.finish_builds('landscape')
        recovery.mark_unavailable(self.out, '子智能体提供方不可用')
        recovery.record(self.out, 'landscape', 'network timeout',
                        stopped=True, agent_state='failed')
        result = run.next_batch(self.out, limit=6, running=1)
        self.assertIn(result['status'], ('recovery_required', 'retry_later'))
        self.assertEqual(result['category'], 'transient')
        self.assertIn('preview_retry', result['options'])
        self.assertNotIn('projectFailure', team._load(self.out/'派发进度.json'))

    def test_fusion_handoff_uses_phase_inflight_and_stage_specific_delivery(self):
        self.start_build('builders-2')
        self.finish_builds()
        state = team._load(self.out/'派发进度.json')
        state.setdefault('lastCalls', {})['integrators'] = {
            'tool': 'subagent', 'args': {'name': 'mc-integrators'}}
        state.setdefault('issued', []).append('integrators')
        state.setdefault('pending', []).append('integrators')
        team._store(self.out/'派发进度.json', state)
        recovery.record(self.out, 'integrators', '额度不足', stopped=True,
                        agent_state='failed', stage='fusion-build')
        route = dict(roleModels={'integrators': {'provider': 'fixture', 'model': 'beta'}},
                     reason='融合师额度不足，改用已授权备用模型')
        preview = recovery.prepare(self.out, 'integrators', 'subagent', routing=route, models=CAT)
        recovery.activate(self.out, 'integrators', preview['digest'], confirmed=True,
                          routing=route, models=CAT)
        state = team._load(self.out/'派发进度.json')
        state['recovery']['integrators']['stage'] = 'fusion-build'
        team._store(self.out/'派发进度.json', state)
        result = recovery.outgoing(self.out, self.plan, state)
        self.assertEqual(result['stage'], 'fusion-build')
        self.assertNotIn('integrators', state['pending'])
        self.assertIn('integrators', state['fusion']['build']['inFlight'])
        self.assertEqual(result['calls'][0]['args']['name'],
                         state['fusion']['first']['integrators']['agent'])
        team._store(self.out/'派发进度.json', state)
        import studio_fusion as panel
        digest = panel._sources(self.out, self.plan, 'build', set(panel.PHASE_SCOPES['build']))
        rel = panel._report_rel('build', 'integrators')
        team._store(self.out/rel, dict(schema=panel.SCHEMA_FUSION_REPORT, phase='build',
                    role='integrators', source_sha256=digest, sources=sorted(digest),
                    decision='adopt', select=None, winner=None, rules=[], issues=[], rework=[],
                    files_written=[rel]))
        self.assertNotEqual(run.next_batch(self.out, limit=6, running=1)['status'], 'waiting')

    def test_fusion_replacement_identity_is_consistent_across_phases(self):
        import studio_fusion as panel
        member = next(m for m in self.plan['integrators'] if m['role'] == 'integrators')
        for reuse in (True, False):
            self.plan['settings']['management'] = dict(
                self.plan['settings'].get('management', {}), fusionScopes=['builders'],
                fusionMode='always', reusePanel=reuse)
            mgmt = panel._management(self.plan)
            state = dict(
                recovery={'integrators': dict(category='exhausted', stopped=True, attempt=1,
                                              stage='fusion-build')},
                transfers={'integrators': dict(
                    kind='subagent', agent='mc-integrators-recovery-1', stage='fusion-build',
                    route={'provider': 'fixture', 'model': 'beta'},
                    reuse=False, dispatched=False, completed=False)},
                fusion={'first': {'integrators': {'tool': 'subagent',
                                                  'agent': 'mc-integrators'}}},
                spent=0, reserved=10000, pending=[], lastCalls={})
            result = recovery.outgoing(self.out, self.plan, state)
            self.assertEqual(result['stage'], 'fusion-build')
            self.assertEqual(result['calls'][0]['tool'], 'subagent')
            self.assertEqual(result['calls'][0]['args']['name'], 'mc-integrators-recovery-1')
            self.assertEqual(result['calls'][0]['args']['model'], 'beta')
            self.assertEqual(state['fusion']['first']['integrators']['agent'],
                             'mc-integrators-recovery-1')
            later = panel._dispatch_calls(self.plan, state, 'review', [member],
                                          {'review'}, {}, mgmt)[0]
            if reuse:
                self.assertEqual(later['tool'], 'send_message')
                self.assertEqual(later['args']['agent'], 'mc-integrators-recovery-1')
            else:
                self.assertEqual(later['tool'], 'subagent')
                self.assertEqual(later['args']['name'], 'mc-integrators-recovery-1-review')
                self.assertEqual(later['args']['model'], 'beta')

    def test_budget_reserves_each_approved_takeover_and_blocks_batch_overrun(self):
        self.plan = team.make_plan('住宅与园林', self.out, mode='custom',
                                   settings=dict(projectLimit=20, maxAgents=6, tokenBudget=50000,
                                                 customTeam=self.counts, scheduling='dependencies'),
                                   size=[33, 24, 33], data_version=5023)
        team._store(self.out/'任务清单.json', self.plan)
        team.roster(self.out, self.plan, team.roster(self.out, self.plan)['digest'])
        self.start_build('builders')
        self.finish_builds('builders-2', 'roofers', 'landscape')
        state = team._load(self.out/'派发进度.json')
        state['reserved'] = 44000
        team._store(self.out/'派发进度.json', state)
        recovery.record(self.out, 'builders-2', '额度不足', stopped=True, agent_state='failed')
        route = dict(roleModels={'builders': {'provider': 'fixture', 'model': 'beta'}},
                     reason='额度不足，改用已授权备用模型')
        preview = recovery.prepare(self.out, 'builders-2', 'subagent', routing=route, models=CAT)
        before = team._load(self.out/'派发进度.json')['reserved']
        recovery.activate(self.out, 'builders-2', preview['digest'], confirmed=True,
                          routing=route, models=CAT)
        after = team._load(self.out/'派发进度.json')
        self.assertEqual(after['reserved'], before + 6000)
        self.assertEqual(after['reservations']['builders-2'], 6000)

    def test_batch_lead_takeover_respects_budget_without_partial_approval(self):
        self.plan = team.make_plan('住宅与园林', self.out, mode='custom',
                                   settings=dict(projectLimit=20, maxAgents=6, tokenBudget=50000,
                                                 customTeam=self.counts, scheduling='dependencies'),
                                   size=[33, 24, 33], data_version=5023)
        team._store(self.out/'任务清单.json', self.plan)
        team.roster(self.out, self.plan, team.roster(self.out, self.plan)['digest'])
        recovery.mark_unavailable(self.out, '整体不可用')
        state = team._load(self.out/'派发进度.json')
        state['reserved'] = 44000
        team._store(self.out/'派发进度.json', state)
        proposal = recovery.lead_plan(self.out)
        self.assertEqual(proposal['status'], 'budget')
        self.assertFalse(team._load(self.out/'派发进度.json').get('transfers'))

    def test_quarantine_requires_recorded_stop_and_locked_model_cannot_change(self):
        self.plan = team.make_plan('住宅与园林', self.out, mode='custom',
                                   settings=dict(projectLimit=20, maxAgents=6,
                                                 customTeam=self.counts, scheduling='dependencies',
                                                 management=dict(modelLocks=['landscape'])),
                                   size=[33, 24, 33], data_version=5023)
        team._store(self.out/'任务清单.json', self.plan)
        team.roster(self.out, self.plan, team.roster(self.out, self.plan)['digest'])
        self.start_build('builders-2')
        path = self.out/'施工/landscape.json'
        path.write_text('{bad json', encoding='utf8')
        with self.assertRaisesRegex(ValueError, '停止'):
            recovery.quarantine(self.out, 'landscape')
        recovery.record(self.out, 'landscape', '文件损坏', stopped=True, agent_state='failed')
        recovery.quarantine(self.out, 'landscape')
        with self.assertRaisesRegex(ValueError, '锁定'):
            recovery.prepare(self.out, 'landscape', 'subagent',
                             routing=dict(roleModels={'landscape': {'provider':'fixture','model':'beta'}},
                                          reason='尝试替换'),
                             models=CAT)

    def test_cli_classifies_without_storing_raw_provider_response(self):
        team._store(self.out/'派发进度.json', dict(
            plan=team._sha256(self.out/'任务清单.json'), spent=0, reserved=6000,
            pending=['builders'], waves=1, issued=['builders'],
            lastCalls={'builders': {'tool': 'subagent', 'args': {'name': 'mc-builders'}}}))
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = recovery.main(['fail','--out',str(self.out),'--role','builders',
                                  '--kind','exhausted','--reason','额度不足',
                                  '--stopped','--agent-state','failed'])
        self.assertEqual(code,0,err.getvalue())
        self.assertNotIn('额度不足', (self.out/'派发进度.json').read_text(encoding='utf8'))
        self.assertIn('余额不足', (self.out/'派发进度.json').read_text(encoding='utf8'))


if __name__ == '__main__':
    unittest.main()
