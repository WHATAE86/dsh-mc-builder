import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'
sys.path.insert(0, str(S))
import deliver
import example_house
import studio_finish as F
import studio_project
import studio_team as T
import studio_tour
from mcgen.quality import digest, store


class FinishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve()
        self.delivery = self.out / '成品'
        self.review = self.out / '主管复核.json'
        self.first = self.out / '验收/版本/0001'
        self.build()

    def build(self, previous=None):
        grid, plan = example_house.scene()
        if previous:
            grid.put(23, 6, 21, 'oak_planks')
        with contextlib.redirect_stdout(io.StringIO()) as log:
            ok = deliver.deliver(grid, plan, self.delivery, '书屋', 5023, auto_split=False, extract=False)
        self.assertTrue(ok, log.getvalue())
        self.lite = next(self.delivery.glob('*.litematic'))
        result = studio_tour.tour(self.delivery, self.out / '巡检', previous=previous, replace=bool(previous))
        self.assertTrue(result['ok'], result['stops'])

    def record(self, *, fail=False):
        prep = F.finish(self.out, self.delivery)
        self.assertEqual(prep['verdict'], 'prepare', prep)
        record = dict(sha256=prep['sha256'], evidence=prep['evidence'], reviewer='测试主管',
                      checks={k: dict(ok=True, detail=k + '：已核对入口和二层') for k in F.CHECKS})
        if fail:
            record['checks']['艺术'] = dict(ok=False, detail='书架挡窗')
            record['issues'] = [dict(at=[23, 6, 21], owner='内饰师', reason='降低书架，露出采光面')]
        return record

    def submit(self, record, **kwargs):
        store(self.review, record)
        return F.finish(self.out, self.delivery, self.review, **kwargs)

    def test_plan_cli_and_replay_keep_archive(self):
        plan = dict(size=[33,24,33], ground_y=3, zones=[
            dict(id='house', name='书屋', kind='building', rect=[0,32,0,32], max_y=23)])
        path = self.out / '总体规划.json'
        store(path, plan)
        self.assertEqual(F.finish(self.out, self.delivery)['verdict'], 'pause')
        self.assertTrue(studio_project.collect(self.out, delivery=self.delivery)['ok'])
        a = self.record()
        store(path, dict(plan, ground_y=2))
        self.assertEqual(self.submit(a)['verdict'], 'pause')
        store(path, plan)
        cmd = [sys.executable, '-B', str(S/'studio_finish.py'), '--out', str(self.out),
               '--delivery', str(self.delivery), '--review', str(self.review)]
        result = subprocess.run(cmd, text=True, encoding='utf-8', cwd=self.out, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        info = json.loads(result.stdout)
        self.assertTrue(info['ok'] and info['site'])
        self.assertFalse(info['independent_review'])
        self.assertTrue((self.first / '总图/site.png').is_file())
        self.assertEqual(self.submit(a)['verdict'], 'pause')
        self.assertEqual(F.load(self.out / '验收/验收.json'), info)

    def test_stale_missing_or_false_evidence_never_passes(self):
        a = self.record()
        self.assertEqual(self.submit(dict(a, evidence='旧版本'))['verdict'], 'pause')
        self.assertEqual(self.submit(dict(a, checks={}))['verdict'], 'pause')
        self.assertEqual(self.submit(dict(a, issues=[dict(at=[33,0,0], owner='A', reason='B')]))['verdict'], 'pause')
        tour = self.out / '巡检/巡检.json'
        report = F.load(tour)
        store(tour, dict(report, ok=False))
        self.assertEqual(F.finish(self.out, self.delivery)['verdict'], 'pause')
        store(tour, report)
        gate = self.delivery / '交付审查报告.json'
        original = F.load(gate)
        store(gate, {'ok': True, 'sha256': a['sha256']})
        self.assertEqual(self.submit(self.record())['verdict'], 'pause')
        store(gate, original)
        (self.delivery / '预览/总览.png').write_bytes(b'changed')
        self.assertIn('G7_replay', self.submit(self.record())['failures'][0])
        (self.out / '巡检/巡检.png').write_bytes(b'stale')
        self.assertEqual(self.submit(a)['verdict'], 'pause')
        self.assertFalse(self.first.exists())

    def test_rework_keeps_versions_and_comparison(self):
        a = self.record(fail=True)
        result = self.submit(a, retries=1)
        self.assertEqual(result['verdict'], 'rework', result)
        self.assertEqual(F.load(self.first / '局部返工.json')['issues'], a['issues'])
        self.assertEqual(self.submit(a)['verdict'], 'pause')
        self.build(previous=self.first / '巡检')
        self.assertEqual(self.submit(a)['verdict'], 'pause')
        studio_tour.tour(self.delivery, self.out / '巡检', replace=True)
        self.assertIn('同机位', F.finish(self.out, self.delivery)['failures'][0])
        self.assertTrue(studio_project.collect(self.out, delivery=self.delivery)['ok'])
        result = self.submit(self.record())
        self.assertEqual(result['verdict'], 'pass', result)
        self.assertEqual(result['version'], 2)
        self.assertEqual(digest(self.first / '成品' / self.lite.name), a['sha256'])
        self.assertEqual(F.load(self.first.parent / '0002/巡检/巡检.json')['previous']['sha256'], a['sha256'])

    def test_budget_is_not_reset_by_later_args(self):
        self.assertEqual(self.submit(self.record(fail=True), retries=1)['verdict'], 'rework')
        self.build(previous=self.first / '巡检')
        second = self.submit(self.record(fail=True), retries=3)
        self.assertEqual(second['verdict'], 'pause')
        self.assertEqual(second['retries_used'], 1)
        self.assertIn('等待用户', second['failures'][-1])
        self.assertEqual(F.finish(self.out, self.delivery)['verdict'], 'pause')

    def test_team_veto_and_old_roster_cannot_be_skipped(self):
        task = T.make_plan(example_house.scene()[1]['brief'], self.out, data_version=5023, size=(33,24,33),_legacy_demo=True)
        store(self.out / '任务清单.json', task)
        T.roster(self.out, task, confirmed=T.roster(self.out, task)['digest'],accept_lead=True)
        image = self.out / '方案对比.png'
        image.write_bytes((self.delivery / '预览/总览.png').read_bytes())
        store(self.out / '方案对比.json', dict(sheet_sha256=digest(image), entries=task['roles']))
        store(self.out / '约束检查.json', dict(ok=True, checks=[dict(name=k, ok=True) for k in
              ('file_isolation', 'no_projection_stacking', 'design_data_buildable')]))
        fusion = self.out / '融合方案.json'
        store(fusion, dict(ok=True, blocks=[], plan={}))
        op = self.out / task['reviewer']['opinion_file']
        op.parent.mkdir()
        ev = dict(gate_ok=True, gate_sha256=digest(self.delivery / '交付审查报告.json'),
                  litematic_sha256=digest(self.lite), comparison_sha256=digest(image), fusion_sha256=digest(fusion))
        store(op, dict(schema=T.SCHEMA_OPINION, verdict='rework', evidence=ev, issues=['窗挡住了']))
        a = self.record()
        veto = self.submit(a)
        self.assertEqual(veto['verdict'], 'pause', veto)
        self.assertIn('R7', veto['failures'][0])
        store(op, dict(schema=T.SCHEMA_OPINION, verdict='pass', evidence=ev, issues=[]))
        self.assertEqual(self.submit(a)['verdict'], 'pause')
        fresh = self.record()
        store(self.out / '任务清单.json', dict(task, brief='不同的任务'))
        self.assertEqual(F.finish(self.out, self.delivery)['verdict'], 'pause')
        store(self.out / '任务清单.json', task)
        result = self.submit(fresh)
        self.assertTrue(result['ok'] and result['independent_review'], result)


if __name__ == '__main__':
    unittest.main()
