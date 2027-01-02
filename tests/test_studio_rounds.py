"""Local round trips through the real plan, preview and batch scheduler; no agent calls."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
import studio_budget as budget
import studio_rounds as rounds
import studio_run as run
import studio_team as team


class DesignRounds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve()
        self.progress = self.out / rounds.STATE
        self.proposal = self.out / 'proposals/designers.json'
        self.other = self.out / 'proposals/designers-2.json'
        self.opinion = self.out / '融合/integrators.json'

    def start(self, **changes):
        opts = dict(customTeam=budget.normalize_team(dict(designers=2, integrators=1, builders=1)),
                    projectLimit=8, maxAgents=4, autoBatch=True, tokenBudget=0,
                    management=dict(reusePanel=False, fusionScopes=['designers'], fusionMode='always'),
                    roleModels={'designers': {'provider': 'test', 'model': 'fixture'}})
        opts.update(changes)
        self.plan = team.make_plan('测试庭院', self.out, mode='custom', settings=opts,
                                   size=[12, 12, 12], data_version=5023)
        team._store(self.out / '任务清单.json', self.plan)
        listing = team.roster(self.out, self.plan)
        team.roster(self.out, self.plan, listing['digest'], accept_lead=True)
        initial = self.next(usage=123)
        self.assertEqual(initial['stage'], 'design')
        for call in initial['calls']:
            self.write(call['role'], 1)
        self.assertEqual(self.next(spent=20400)['status'], 'preview')

    def next(self, limit=4, running=1, **kwargs):
        return run.next_batch(self.out, limit=limit, running=running, **kwargs)

    def write(self, role, x):
        owned = next(m['owned_files'] for m in self.plan['roles'] if m['role'] == role)
        meta = dict(brief='测试', origin=[0, 0, 0], revision=str(x), buildings=[], roofs=[],
                    seeds=[], targets=[], portals=[], views=[])
        team._store(self.out / owned[0], dict(schema=team.SCHEMA_PROPOSAL, kind='draft', role=role,
                    size=self.plan['size'], data_version=5023, plan=meta, files_written=owned,
                    blocks=[[x, 1, 1, 'minecraft:stone']]))
        for name in owned[1:]:
            path = self.out / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(f'raise AssertionError({x})', encoding='utf8')

    def fuse(self):
        result = self.next()
        self.assertEqual(result['stage'], 'integrate')
        team._store(self.opinion, dict(schema=team.SCHEMA_INTEGRATOR, choice='whole',
                                       select='designers', files_written=['融合/integrators.json']))
        self.assertEqual(self.next()['status'], 'fuse')
        self.assertTrue(team.fuse(self.out)['ok'])
        return result['calls'][0]

    def cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rounds.main([*args, '--out', str(self.out)])
        return json.loads(output.getvalue())

    def test_add_preview_and_restore_keep_agent_identity_and_spending(self):
        self.start()
        original_plan = (self.out / '任务清单.json').read_bytes()
        self.assertEqual(self.fuse()['tool'], 'subagent')
        self.assertEqual(rounds.quality_for(self.out, self.plan, 'designers'), 'high')
        spec = self.out / '设计规范.json'
        team._store(spec, dict(phase='design', rules=['保留庭院', '旧稿'], decisions={
            'prepare': {'rules': ['保留庭院']}, 'design': {'rules': ['旧稿']}}))
        before = team._load(self.progress)
        before['designDecision'] = 'stale'
        before['checkedPhases'] = dict(prepare='before', design='expired')
        team._store(self.progress, before)
        original = self.proposal.read_bytes()
        untouched = self.other.read_bytes()
        cmd = ['add', '--role', 'designers', '--note', '改变主楼布局', '--quality', 'quick']
        ask = self.cli(*cmd)
        self.assertEqual(ask['status'], 'confirmation_required')
        self.assertEqual(ask['tokenEstimate'], budget.RATES['design'] + budget.RATES['integrate'])
        self.assertEqual(self.proposal.read_bytes(), original)
        self.assertEqual(team._load(self.progress), before)
        self.assertFalse((self.out / rounds.ARCHIVE).exists())
        with self.assertRaises(ValueError):
            self.cli(*cmd, '--confirmed', '--expect', 'stale')
        result = self.cli(*cmd, '--confirmed', '--expect', ask['digest'])
        self.assertEqual(result['status'], 'ready')
        self.assertEqual(self.other.read_bytes(), untouched)
        self.assertFalse(self.proposal.exists())
        self.assertFalse(self.opinion.exists())
        for path in ('方案对比.png', '方案对比.json', '约束检查.json', '融合方案.json', '对比/designers.png'):
            self.assertFalse((self.out / path).exists())
        self.assertEqual(team._load(spec)['rules'], ['保留庭院'])
        after = team._load(self.progress)
        for field in ('baseline', 'reserved', 'spent', 'issued', 'waves', 'startedStages', 'fusion'):
            self.assertEqual(before[field], after[field])
        self.assertNotIn('drafts', after)
        self.assertNotIn('designDecision', after)
        self.assertEqual(after['checkedPhases'], {'prepare': 'before'})
        self.assertEqual(rounds.quality_for(self.out, self.plan, 'designers'), 'quick')
        self.assertEqual(rounds.quality_for(self.out, self.plan, 'designers-2'), 'high')
        self.assertEqual(self.next(running=4)['status'], 'capacity')
        batch = self.next()
        call, = batch['calls']
        self.assertEqual(call['tool'], 'send_message')
        self.assertEqual(call['args']['agent'], 'mc-designers')
        self.assertNotIn('model', call['args'])
        self.assertIn('改变主楼布局', call['args']['message'])
        self.assertIn('15000', call['args']['message'])
        self.assertEqual(batch['reserved'], before['reserved'] + budget.RATES['design'])
        self.assertEqual(self.next()['status'], 'waiting')
        hist = self.cli('history')
        self.assertEqual(hist['current'], 2)
        self.assertIsNone(hist['rounds'][1]['drafts'][0]['file'])
        self.assertEqual((self.out / hist['rounds'][0]['drafts'][0]['file']).read_bytes(), original)
        preview = self.cli('preview', '--role', 'designers', '--round', '1')
        with Image.open(self.out / preview['file']) as image:
            self.assertEqual(image.size, (960, 600))
        self.assertTrue((self.out / preview['plan_view']).is_file())
        self.write('designers', 3)
        self.assertEqual(self.next()['status'], 'preview')
        self.assertEqual(self.fuse()['tool'], 'send_message')
        reserved = team._load(self.progress)['reserved']
        restored = self.cli('restore', '--round', '1', '--confirmed')
        self.assertEqual(restored['number'], 3)
        self.assertEqual(self.proposal.read_bytes(), original)
        self.assertEqual((self.out / 'sketches/designers_sketch.py').read_text(), 'raise AssertionError(1)')
        self.assertFalse((self.out / '融合方案.json').exists())
        self.assertFalse(self.opinion.exists())
        self.assertEqual(rounds.quality_for(self.out, self.plan, 'designers'), 'high')
        self.assertEqual(self.next()['status'], 'preview')
        self.assertEqual(team._load(self.progress)['reserved'], reserved)
        with self.assertRaises(ValueError):
            team.fuse(self.out)
        panel = self.fuse()
        self.assertEqual(panel['tool'], 'send_message')
        self.assertEqual(panel['args']['agent'], 'mc-integrators')
        self.assertIn('重新独立评选', panel['args']['message'])
        self.assertEqual((self.out / '任务清单.json').read_bytes(), original_plan)

    def test_managed_drafts_refine_then_restore_without_asking_for_quality(self):
        self.start(draftQuality='auto')
        self.assertEqual(rounds.quality_for(self.out,self.plan,'designers'),'quick')
        self.cli('refine','--role','designers','--source','designers=主楼','--confirmed')
        self.assertEqual(rounds.quality_for(self.out,self.plan,'designers'),'standard')
        self.assertEqual(rounds.quality_for(self.out,self.plan,'designers-2'),'quick')
        self.assertIn('50000',self.next()['calls'][0]['args']['message'])
        self.write('designers',3)
        self.assertEqual(self.next()['status'],'preview')
        self.cli('restore','--round','1','--confirmed')
        self.assertEqual(rounds.quality_for(self.out,self.plan,'designers'),'quick')

    def test_all_then_refine_across_rounds_and_restore_one_seat(self):
        self.start(draftQuality='standard')
        self.cli('redo', '--all', '--confirmed')
        self.assertFalse(self.other.exists())
        for x in (2, 3):
            call, = self.next(limit=2)['calls']
            self.assertEqual(call['tool'], 'send_message')
            self.write(call['role'], x)
        self.assertEqual(self.next()['status'], 'preview')
        self.cli('refine', '--role', 'designers', '--role', 'designers-2', '--source', '1:designers=主楼',
                 '--source', 'designers-2=院落', '--quality', 'fine', '--confirmed')
        batch = self.next()
        self.assertEqual(len(batch['calls']), 2)
        for call in batch['calls']:
            msg = call['args']['message']
            self.assertIn('设计历史/0001/proposals/designers.json：主楼', msg)
            self.assertIn('设计历史/0002/proposals/designers-2.json：院落', msg)
            self.assertIn('禁止盲叠', msg)
            self.write(call['role'], 4)
        self.assertEqual(self.next()['status'], 'preview')
        self.cli('restore', '--round', '1', '--role', 'designers-2', '--confirmed')
        self.assertEqual(team._load(self.proposal)['blocks'][0][0], 4)
        self.assertEqual(team._load(self.other)['blocks'][0][0], 1)
        self.assertEqual(rounds.quality_for(self.out, self.plan, 'designers'), 'fine')
        self.assertEqual(rounds.quality_for(self.out, self.plan, 'designers-2'), 'standard')
        self.assertEqual(self.next()['status'], 'preview')
        self.assertEqual(self.next()['calls'][0]['tool'], 'subagent')  # first actual panel dispatch

    def test_incomplete_unsafe_or_late_changes_never_overwrite(self):
        self.start()
        for args in [('redo',), ('add', '--role', 'integrators'), ('add', '--role', '../designers'),
                     ('refine', '--role', 'designers', '--source', 'designers='),
                     ('refine', '--role', 'designers', '--source', '9:designers=塔楼'),
                     ('restore', '--round', '-1')]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.cli(*args, '--confirmed')
        prior = self.proposal.read_bytes()
        self.proposal.write_bytes(prior + b' ')
        with self.assertRaisesRegex(ValueError, '未收齐'):
            self.cli('redo', '--all', '--confirmed')
        self.proposal.write_bytes(prior)
        self.cli('redo', '--role', 'designers', '--confirmed')
        with self.assertRaisesRegex(ValueError, '未收齐'):
            self.cli('restore', '--round', '1', '--confirmed')
        self.next()
        self.write('designers', 2)
        self.assertEqual(self.next()['status'], 'preview')
        archive = self.out / '设计历史/0001/proposals/designers.json'
        archive.write_bytes(prior + b' ')
        with self.assertRaisesRegex(ValueError, '历史文件'):
            self.cli('restore', '--round', '1', '--confirmed')
        with self.assertRaisesRegex(ValueError, '历史文件'):
            self.cli('preview', '--round', '1', '--role', 'designers')
        self.fuse()
        self.assertEqual(self.next()['stage'], 'build')
        with self.assertRaisesRegex(ValueError, '施工'):
            self.cli('redo', '--all', '--confirmed')
        self.assertTrue(self.proposal.is_file())

    def test_old_panel_and_model_code_survive_upgrade_and_retry(self):
        self.start()
        self.fuse()
        state = team._load(self.progress)
        state.pop('designPanel')  # Project predating design rounds.
        team._store(self.progress, state)
        self.cli('redo', '--role', 'designers-2', '--confirmed')
        state = team._load(self.progress)
        calls = team.dispatch_calls(self.plan, stage='design')
        target = dict(calls[1], modelCode='M2')
        routed, = rounds.route_batch(self.out, self.plan, state, 'design', [target])
        self.assertEqual(routed['modelCode'], 'M2')
        self.assertEqual(routed['args']['agent'], 'mc-designers-2')
        self.assertEqual(set(routed['args']), {'agent', 'message'})
        self.assertEqual(self.next()['calls'][0]['tool'], 'send_message')
        self.assertEqual(self.next(resume=True)['calls'][0]['tool'], 'send_message')
        self.write('designers-2', 4)
        self.assertEqual(self.next()['status'], 'preview')
        self.cli('restore', '--round', '1', '--confirmed')
        self.assertEqual(self.next()['status'], 'preview')
        self.assertEqual(self.fuse()['tool'], 'send_message')

    def test_reference_changed_before_dispatch_cannot_reserve_or_dispatch(self):
        self.start()
        self.cli('refine', '--role', 'designers-2', '--source', 'designers=庭院', '--confirmed')
        before = self.progress.read_bytes()
        (self.out / '设计历史/0001/proposals/designers.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, '历史文件'):
            self.next()
        self.assertEqual(self.progress.read_bytes(), before)

    def test_budget_preserves_old_files(self):
        self.start(tokenBudget=30000)
        before = self.progress.read_bytes()
        stop = self.cli('add', '--role', 'designers', '--confirmed')
        self.assertEqual(stop['status'], 'budget')
        self.assertEqual(self.progress.read_bytes(), before)
        self.assertTrue(self.proposal.is_file())
        self.assertFalse((self.out / rounds.ARCHIVE).exists())

    def test_rollback_on_state_write_error_and_dispatch_lock(self):
        self.start()
        before = self.progress.read_bytes()
        proposal = self.proposal.read_bytes()
        save = run._save

        def fail_state(path, value):
            if path == self.progress:
                raise OSError('disk full')
            save(path, value)

        with patch.object(run, '_save', side_effect=fail_state), self.assertRaises(OSError):
            self.cli('redo', '--all', '--confirmed')
        self.assertEqual(self.progress.read_bytes(), before)
        self.assertEqual(self.proposal.read_bytes(), proposal)
        self.assertTrue((self.out / '方案对比.png').is_file())
        self.assertFalse((self.out / '设计历史/0001').exists())
        lock = self.out / '.studio-dispatch.lock'
        lock.touch(exist_ok=False)
        with self.assertRaises(FileExistsError):
            self.cli('redo', '--all', '--confirmed')
        self.assertTrue(lock.exists())
