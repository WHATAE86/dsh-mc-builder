"""主管提案、锁定、预算与执行期安全调整的重点测试（全部在临时目录）。"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import studio as S
import studio_budget as B
import studio_manager as M
import studio_policy as P
import studio_run as R
import studio_team as T

REASON = '按住宅需求配置规划、设计、融合与施工席位，尊重用户人数与模型锁定，控制预算并保留阶段验收。'
MODELS = dict(available=True, models=[
    dict(provider='mock', model='alpha', label='Alpha'),
    dict(provider='mock', model='beta', label='Beta'),
])
INITIAL_TEAM = dict(zip(B.ROLE_KEYS, (1, 0, 2, 1, 2, 0, 0, 0, 0, 0, 1, 0, 0)))


def base_settings(**overrides):
    data = dict(S.DEFAULT, **S._defaults(), selected=[], customTeam={})
    data['maxAgents'] = 8
    data.update(overrides)
    return data


def management(**overrides):
    return P.normalize_management(overrides)


def team(**overrides):
    return B.normalize_team(dict(INITIAL_TEAM, **overrides))


class ManagerCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.out = self.root / 'project'
        self.out.mkdir()
        self.settings_file = self.root / 'settings.json'
        self.models_file = self.root / 'models.json'
        self.proposal_file = self.root / 'proposal.json'
        self.models_file.write_text(json.dumps(MODELS), encoding='utf8')

    def write_settings(self, **overrides):
        data = base_settings(**overrides)
        self.settings_file.write_text(json.dumps(data, ensure_ascii=False), encoding='utf8')
        return data

    def write_proposal(self, **overrides):
        payload = dict(team=team(), reason=REASON)
        payload.update(overrides)
        self.proposal_file.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf8')
        return payload

    def call(self, *args):
        buf = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = M.main(list(args))
        text = buf.getvalue().strip()
        self.last_stderr = err.getvalue().strip()
        return code, (json.loads(text) if text else None)

    def patch_plan(self, *, management=None, tokenBudget=None, customTeam=None,
                   selection=None, reuse=None):
        plan = T._load(self.out / M.PLAN_FILE)
        if management is not None:
            plan['settings']['management'] = management
        if tokenBudget is not None:
            plan['settings']['tokenBudget'] = tokenBudget
            plan['budget']['tokenBudget'] = tokenBudget
        if customTeam is not None:
            plan['settings']['customTeam'] = customTeam
        if selection is not None:
            plan['settings']['selection'] = selection
        if reuse is not None:
            plan['settings']['reuse'] = reuse
        T._store(self.out / M.PLAN_FILE, plan)
        state_path = self.out / M.STATE_FILE
        if state_path.is_file():
            state = T._load(state_path)
            state['plan'] = T._sha256(self.out / M.PLAN_FILE)
            T._store(state_path, state)
        return plan

    def propose(self, *, confirmed=False, proposal=True, models=True):
        args = ['propose', '--out', str(self.out), '--brief', '带庭院的山地住宅',
                '--size', '24,18,24', '--data-version', '5023', '--settings-file', str(self.settings_file)]
        if proposal:
            args += ['--proposal', str(self.proposal_file)]
        if models:
            args += ['--models', str(self.models_file)]
        if confirmed:
            args.append('--confirmed')
        return self.call(*args)

    def adjust(self, *, confirmed=False, proposal=None):
        path = proposal or self.proposal_file
        args = ['adjust', '--out', str(self.out), '--proposal', str(path),
                '--models', str(self.models_file)]
        if confirmed:
            args.append('--confirmed')
        return self.call(*args)

    def seed_state(self, plan, **overrides):
        state = dict(plan=T._sha256(self.out / M.PLAN_FILE), spent=0,
                     reserved=B.LEAD_ESTIMATE, pending=[], waves=1,
                     issued=['planners', 'designers', 'designers-2', 'integrators'],
                     startedStages=['prepare', 'design', 'integrate'],
                     fusion=dict(phases=['design'], reused=True))
        state.update(overrides)
        T._store(self.out / M.STATE_FILE, state)
        return state


class PolicyAndSummary(ManagerCase):
    def test_default_management_and_validation(self):
        m = M.normalize_management()
        self.assertEqual(m['mode'], 'manual')
        self.assertEqual(m['fusionScopes'], ['designers'])
        self.assertTrue(m['reusePanel'])
        with self.assertRaises(ValueError):
            M.normalize_management({'mode': 'unknown'})
        with self.assertRaises(ValueError):
            M.normalize_management({'mode': 'auto', 'fusionMode': 'conflicts',
                                    'fusionPhases': ['prepare']})
        with self.assertRaises(ValueError):
            M._validate_fusion_phases([], management(mode='auto'))
        with self.assertRaises(ValueError):
            M.normalize_management({'collaboration': {'review': 'compete'}})

    def test_summary_counts_non_reuse_extra_seats_and_calls(self):
        sel = dict(mode='auto', fusionMode='always',
                   fusionScopes=['planners', 'designers', 'builders', 'review'], reusePanel=True)
        settings = self.write_settings(management=management(**sel))
        t = team()
        reused = P.management_summary(t, settings)
        self.assertEqual(reused['extraSeats'], 0)
        self.assertEqual(reused['fusionCalls'], 4)
        self.assertIn('prepare', reused['fusionPhases'])
        settings['management'] = management(**dict(sel, reusePanel=False))
        fresh = P.management_summary(t, settings)
        self.assertEqual(fresh['extraSeats'], 3)
        self.assertEqual(fresh['fusionCalls'], 4)
        self.assertEqual(fresh['tokenEstimate'], reused['tokenEstimate'])

    def test_fusion_phases_are_participation_list(self):
        sel = dict(mode='auto', fusionMode='auto', fusionPhases=['design', 'build'],
                   fusionScopes=['designers', 'builders'])
        settings = self.write_settings(management=management(**sel))
        stats = P.management_summary(team(), settings)
        self.assertEqual(stats['fusionPhases'], ['design', 'build'])


class ProposeFlow(ManagerCase):
    def test_smart_shortcut_requires_approval_without_rewriting_manual_preferences(self):
        self.write_settings(mode='smart',customTeam=team(),management=management(mode='manual',countLocks=['builders']))
        original=self.settings_file.read_bytes()
        self.write_proposal(team=team(builders=3))
        self.assertEqual(self.propose()[0],1)
        self.write_proposal(team=team())
        self.assertEqual(self.propose(confirmed=True)[0],1)
        code,preview=self.propose()
        self.assertEqual(code,0,self.last_stderr)
        self.assertEqual(preview['status'],'preview')
        self.assertFalse((self.out/M.PLAN_FILE).exists())
        self.assertEqual(self.propose(confirmed=True)[1]['status'],'confirmed')
        self.assertEqual(self.settings_file.read_bytes(),original)
        self.assertEqual(R.next_batch(self.out,limit=8,running=1)['status'],'confirmation_required')

    def test_omitted_models_preserve_every_user_lock(self):
        locked={'integrators':dict(provider='mock',model='alpha')}
        self.write_settings(customTeam=team(),roleModels=locked,
                            management=management(mode='auto',modelLocks=['integrators','builders']))
        self.write_proposal(team=team(),roleModels={})
        raw=T._load(self.proposal_file);raw.pop('roleModels',None);T._store(self.proposal_file,raw)
        self.assertEqual(self.propose(models=False)[0],1)
        code,result=self.propose()
        self.assertEqual(code,0,result)
        self.assertEqual(result['roleModels'],locked)
        self.assertNotIn('selected',result['settings'])
        self.assertNotIn('github',result['settings'])
        self.write_proposal(team=team(),roleModels={'builders':dict(provider='mock',model='beta')})
        self.assertEqual(self.propose()[0],1)

    def test_manual_respects_settings_and_studio_defaults(self):
        home = self.root / 'home'
        home.mkdir()
        settings = self.write_settings(mode='custom', customTeam=team(),
                                       management=management(mode='manual'))
        (home / 'studio.json').write_text(json.dumps(dict(settings=settings)), encoding='utf8')
        # Both --studio invocations must read this fixture, not the user's active mode.
        env = patch.dict(os.environ, MC_STUDIO_HOME=str(home))
        env.start()
        self.addCleanup(env.stop)
        code, result = self.call('propose', '--out', str(self.out), '--brief', '山地住宅',
                                 '--size', '24,18,24', '--data-version', '5023', '--studio')
        self.assertEqual(code, 0, result)
        self.assertEqual(result['status'], 'manual')
        self.assertEqual(result['team'], team())
        plan = T._load(self.out / M.PLAN_FILE)
        self.assertEqual(plan['settings']['team'], team())
        self.assertEqual(plan['settings']['management']['mode'], 'manual')
        self.assertTrue((self.out / M.DISPATCH_FILE).is_file())
        self.write_proposal(team=team(designers=3))
        code, err = self.call('propose', '--out', str(self.out), '--brief', '山地住宅',
                              '--size', '24,18,24', '--data-version', '5023', '--studio',
                              '--proposal', str(self.proposal_file))
        self.assertEqual(code, 1)
        self.assertIn('manual', self.last_stderr)

    def test_assisted_preview_and_digest_bound_confirmation(self):
        self.write_settings(management=management(mode='assisted', dynamic=True))
        self.write_proposal()
        code, preview = self.propose()
        self.assertEqual(code, 0)
        self.assertEqual(preview['status'], 'preview')
        self.assertFalse((self.out / M.PLAN_FILE).exists())
        record = T._load(self.out / M.PROPOSAL_FILE)
        self.assertEqual(record['digest'], preview['digest'])
        self.assertEqual(record['status'], 'preview')
        # 预览后换提案，确认必须失败
        self.write_proposal(team=team(designers=3))
        code, _ = self.propose(confirmed=True)
        self.assertEqual(code, 1)
        self.assertFalse((self.out / M.PLAN_FILE).exists())
        # 原提案确认放行
        self.write_proposal()
        code, confirmed = self.propose(confirmed=True)
        self.assertEqual(code, 0)
        self.assertEqual(confirmed['status'], 'confirmed')
        self.assertEqual(confirmed['digest'], preview['digest'])
        self.assertTrue((self.out / M.PLAN_FILE).is_file())
        plan = T._load(self.out / M.PLAN_FILE)
        self.assertEqual(plan['settings']['management']['mode'], 'assisted')
        self.assertTrue(plan['settings']['management']['showPlan'])

    def test_auto_direct_and_forbidden_fields(self):
        self.write_settings(management=management(mode='auto'))
        self.write_proposal()
        code, result = self.propose()
        self.assertEqual(code, 0)
        self.assertEqual(result['status'], 'ready')
        self.assertTrue(result['taskListWritten'])
        self.assertEqual(T._load(self.out / M.PLAN_FILE)['settings']['team'], team())
        for bad in ({'tokenBudget': 10}, {'maxAgents': 4}, {'management': {'mode': 'auto'}},
                    {'customTeam': team()}, {'unknown': 1}, {'reason': '太短'}):
            self.write_proposal(**bad)
            code, _ = self.propose()
            self.assertEqual(code, 1, bad)
        code, _ = self.call('propose', '--out', str(self.out), '--brief', '住宅',
                            '--size', '24,18,24', '--data-version', '5023',
                            '--settings-file', str(self.settings_file))
        self.assertEqual(code, 1)

    def test_models_authorization_locks_and_one_designer_rule(self):
        self.write_settings(
            roleModels={'designers': dict(provider='mock', model='alpha')},
            customTeam=team(),
            management=management(mode='auto', countLocks=['planners'],
                                  modelLocks=['designers']))
        self.write_proposal(roleModels={'designers': dict(provider='mock', model='alpha'),
                                        'builders': dict(provider='mock', model='beta')})
        code, result = self.propose()
        self.assertEqual(code, 0)
        self.assertEqual(result['roleModels']['builders'], dict(provider='mock', model='beta'))
        self.assertEqual(T._load(self.out / M.PLAN_FILE)['settings']['roleModels']['builders'],
                         dict(provider='mock', model='beta'))
        # 改锁定人数、锁定模型、未授权模型、无授权清单均拒绝
        for bad in ({'team': team(planners=2)},
                    {'roleModels': {'designers': dict(provider='mock', model='beta')}},
                    {'roleModels': {'builders': dict(provider='mock', model='gamma')}}):
            self.write_proposal(**bad)
            self.assertEqual(self.propose()[0], 1, bad)
        self.write_proposal(roleModels={'builders': dict(provider='mock', model='beta')})
        self.assertEqual(self.propose(models=False)[0], 1)
        # autoModels=false 不允许为未配置岗位新选模型
        settings = self.write_settings(management=management(mode='auto', autoModels=False))
        self.write_proposal(roleModels={'builders': dict(provider='mock', model='beta')})
        self.assertEqual(self.propose()[0], 1)
        # autoModels=false 也不允许改或清除已指定模型；缺 models 清单不允许任何模型变更
        self.write_settings(roleModels={'builders': dict(provider='mock', model='alpha')},
                            management=management(mode='auto', autoModels=False))
        for bad in ({'roleModels': {'builders': dict(provider='mock', model='beta')}},
                    {'roleModels': {'builders': {'provider': None, 'model': None}}}):
            self.write_proposal(team=team(), **bad)
            self.assertEqual(self.propose()[0], 1, bad)
        self.write_settings(management=management(mode='auto'))
        self.write_proposal(team=team(), roleModels={'builders': {'provider': None, 'model': None}})
        self.assertEqual(self.propose(models=False)[0], 1)
        # 1 个设计师 + 独立融合：必须勾选非设计范围且有对应岗位
        settings['management'] = management(mode='auto', fusionScopes=['builders'])
        settings['customTeam'] = team()
        self.write_settings(management=settings['management'], customTeam=settings['customTeam'])
        self.write_proposal(team=team(designers=1, builders=2))
        code, result = self.propose()
        self.assertEqual(code, 0, result)
        self.write_settings(management=management(mode='auto', fusionScopes=['designers']))
        self.assertEqual(self.propose()[0], 1)

    def test_hard_budget_and_non_reuse_limit(self):
        self.write_settings(management=management(mode='auto'), tokenBudget=12000)
        self.write_proposal()
        code, result = self.propose()
        self.assertEqual(code, 0)
        self.assertEqual(result['status'], 'askBudget')
        self.assertFalse((self.out / M.PLAN_FILE).exists())
        self.write_settings(management=management(mode='auto', askBudget=False), tokenBudget=12000)
        code, result = self.propose()
        self.assertEqual(result['status'], 'budget')
        self.assertFalse((self.out / M.PLAN_FILE).exists())
        # 非复用额外融合席位必须计入项目总人数
        self.write_settings(management=management(mode='auto', reusePanel=False,
                                                  fusionMode='auto',
                                                  fusionPhases=['design', 'build'],
                                                  fusionScopes=['designers', 'builders']),
                            projectLimit=8)
        self.assertEqual(self.propose()[0], 1)
        self.assertFalse((self.out / M.PLAN_FILE).exists())

    def test_management_kept_for_one_designer_and_selection_reuse_preserved(self):
        single = B.normalize_team(dict(planners=1, designers=1, integrators=1))
        self.write_settings(
            selection='manual', reuse='specified', customTeam=single,
            management=management(mode='auto', fusionScopes=['planners'], fusionMode='auto'))
        self.write_proposal(team=single)
        code, result = self.propose()
        self.assertEqual(code, 0, result)
        plan = T._load(self.out / M.PLAN_FILE)
        self.assertEqual(plan['settings']['selection'], 'manual')
        self.assertEqual(plan['settings']['reuse'], 'specified')
        self.assertEqual(plan['settings']['management']['fusionScopes'], ['planners'])

class AdjustFlow(ManagerCase):
    def test_new_future_role_after_design_and_no_reopening_planning(self):
        self.prepare_project()
        self.seed_state(T._load(self.out / M.PLAN_FILE))
        self.write_proposal(team=team(builders=3,roofers=1,interiors=1))
        code,result=self.adjust()
        self.assertEqual(code,0,result)
        self.assertEqual(result['added'],{'interiors':1})
        self.write_proposal(team=team(builders=3,roofers=1,interiors=1,researchers=1))
        self.assertEqual(self.adjust()[0],1)

    def prepare_project(self, **mgmt_overrides):
        opts = dict(mode='auto', dynamic=True, addRoles=True)
        opts.update(mgmt_overrides)
        self.write_settings(management=management(**opts))
        self.write_proposal(team=team(builders=3, roofers=1))
        code, result = self.propose(confirmed=True)
        self.assertEqual(code, 0, result)
        return result

    def test_guards_protect_dispatched_and_started_work(self):
        self.prepare_project()
        old = self.seed_state(T._load(self.out / M.PLAN_FILE))
        self.patch_plan(management=management(mode='auto', dynamic=False, addRoles=True))
        self.write_proposal(team=team())
        self.assertEqual(self.adjust()[0], 1)
        self.patch_plan(management=management(mode='auto', dynamic=True, addRoles=True))
        for bad in ({'team': team(designers=1)},  # 减员
                    {'team': team(planners=2)},  # 已开工阶段无未派席位
                    {'team': team(researchers=1)},  # 已开工 prepare 不能从无到有补岗
                    {'team': team(integrators=2)},  # 融合已派发
                    {'roleModels': {'designers': dict(provider='mock', model='alpha')}}):  # 已派换模型
            self.write_proposal(**bad)
            self.assertEqual(self.adjust()[0], 1, bad)
        # 未开启 addRoles 不允许启用原本为 0 的岗位
        self.patch_plan(management=management(mode='auto', dynamic=True, addRoles=False))
        self.write_proposal(team=team(builders=3, interiors=1))
        baseline = T._sha256(self.out / M.PLAN_FILE)
        self.assertEqual(self.adjust()[0], 1)
        self.assertEqual(T._sha256(self.out / M.PLAN_FILE), baseline)
        self.assertFalse((self.out / M.LOCK_FILE).exists())

    def test_count_lock_blocks_adjustment(self):
        self.write_settings(customTeam=team(),
                            management=management(mode='auto', dynamic=True, addRoles=True,
                                                  countLocks=['builders']))
        self.write_proposal(team=team())
        self.assertEqual(self.propose()[0], 0)
        self.seed_state(T._load(self.out / M.PLAN_FILE))
        self.write_proposal(team=team(builders=3))
        self.assertEqual(self.adjust()[0], 1)

    def test_fusion_model_frozen_after_checkpoint(self):
        self.prepare_project()
        baseline = team(builders=3, roofers=1)
        state = self.seed_state(T._load(self.out / M.PLAN_FILE),
                                issued=['planners', 'fusion-prepare'], startedStages=['prepare'])
        self.write_proposal(team=baseline,
                            roleModels={'integrators': dict(provider='mock', model='alpha')})
        self.assertEqual(self.adjust()[0], 1)
        self.assertEqual(T._sha256(self.out / M.PLAN_FILE), state['plan'])

    def test_budget_precheck_uses_consumed_state(self):
        self.prepare_project()
        self.patch_plan(tokenBudget=21000)
        state = self.seed_state(T._load(self.out / M.PLAN_FILE), spent=15000, reserved=18000)
        self.write_proposal(team=team(builders=4, roofers=1))
        code, result = self.adjust()
        self.assertEqual(code, 0)
        self.assertEqual(result['status'], 'askBudget')
        self.assertGreater(result['needed'], result['budget'])
        self.assertEqual(T._sha256(self.out / M.PLAN_FILE), state['plan'])

    def test_adjust_checks_full_project_estimate_as_well_as_consumed(self):
        self.prepare_project()
        self.patch_plan(tokenBudget=50000)
        self.seed_state(T._load(self.out / M.PLAN_FILE), spent=1000, reserved=6000)
        self.write_proposal(team=team(builders=4, roofers=1))
        code, result = self.adjust()
        self.assertEqual(code, 0)
        self.assertEqual(result['status'], 'askBudget')
        self.assertGreater(result['needed'], result['budget'])
        self.assertGreaterEqual(result['needed'], result['charged'] + result['delta'])

    def test_safe_adjustment_preserves_identity_progress_and_fusion(self):
        self.prepare_project()
        self.patch_plan(selection='manual', reuse='specified')
        old_plan = T._load(self.out / M.PLAN_FILE)
        old_members = {m['role']: m for key in ('roles', 'builders', 'integrators', 'reviewers')
                       for m in old_plan[key]}
        state = self.seed_state(old_plan, spent=9000, reserved=12000)
        self.write_proposal(team=team(builders=4, roofers=2))
        code, result = self.adjust()
        self.assertEqual(code, 0, result)
        self.assertEqual(result['status'], 'adjusted')
        self.assertEqual(result['added'], {'builders': 1, 'roofers': 1})
        new_plan = T._load(self.out / M.PLAN_FILE)
        self.assertEqual(new_plan['settings']['selection'], 'manual')
        self.assertEqual(new_plan['settings']['reuse'], 'specified')
        self.assertEqual(R._plan(self.out)['settings']['team'], result['team'])
        new_members = {m['role']: m for key in ('roles', 'builders', 'integrators', 'reviewers')
                       for m in new_plan[key]}
        for role in state['issued']:
            for field in ('role', 'agent', 'job', 'kind', 'owned_files'):
                self.assertEqual(old_members[role][field], new_members[role][field])
        after = T._load(self.out / M.STATE_FILE)
        self.assertEqual(after['plan'], T._sha256(self.out / M.PLAN_FILE))
        self.assertEqual(after['fusion'], state['fusion'])
        self.assertEqual(after['pending'], state['pending'])
        self.assertEqual(after['waves'], state['waves'])
        self.assertEqual(after['reserved'], state['reserved'])
        self.assertEqual(after['spent'], state['spent'])
        new_roles = {c['role'] for c in result['calls']}
        self.assertTrue({'builders-4', 'roofers-2'} <= new_roles)
        self.assertTrue((self.out / M.DISPATCH_FILE).is_file())
        logs = T._load(self.out / M.ADJUST_LOG_FILE)
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]['digest'], result['digest'])
        self.assertFalse((self.out / M.LOCK_FILE).exists())

    def test_assisted_adjust_preview_and_confirm(self):
        self.write_settings(management=management(mode='assisted', dynamic=True, addRoles=True))
        self.write_proposal(team=team())
        self.assertEqual(self.propose()[0], 0)
        self.assertEqual(self.propose(confirmed=True)[0], 0)
        state = self.seed_state(T._load(self.out / M.PLAN_FILE))
        self.write_proposal(team=team(builders=3))
        code, preview = self.adjust()
        self.assertEqual(code, 0)
        self.assertEqual(preview['status'], 'preview')
        self.assertEqual(T._sha256(self.out / M.PLAN_FILE), state['plan'])
        self.assertEqual(T._load(self.out / M.ADJUST_PREVIEW_FILE)['digest'], preview['digest'])
        code, applied = self.adjust(confirmed=True)
        self.assertEqual(code, 0)
        self.assertEqual(applied['status'], 'adjusted')
        self.assertEqual(applied['digest'], preview['digest'])
        self.assertNotEqual(T._load(self.out / M.STATE_FILE)['plan'], state['plan'])

    def test_cli_subprocess_reports_errors_and_json(self):
        self.write_settings(management=management(mode='auto'))
        self.write_proposal()
        cmd = [sys.executable, str(SCRIPTS / 'studio_manager.py'), 'propose',
               '--out', str(self.out), '--brief', '山地住宅', '--size', '24,18,24',
               '--data-version', '5023', '--settings-file', str(self.settings_file),
               '--proposal', str(self.proposal_file), '--models', str(self.models_file)]
        done = subprocess.run(cmd, capture_output=True, encoding='utf8', errors='replace')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)['status'], 'ready')
        self.write_proposal(team=team(designers=0))
        done = subprocess.run(cmd, capture_output=True, encoding='utf8', errors='replace')
        self.assertEqual(done.returncode, 1)
        self.assertTrue(done.stderr.strip())


if __name__ == '__main__':
    unittest.main()
