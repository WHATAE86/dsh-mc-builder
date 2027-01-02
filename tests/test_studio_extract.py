"""Tests for post-delivery candidate extraction and candidate pack ZIP."""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'
sys.path.insert(0, str(S))
from mcgen import Grid, catalog, components, quality
import studio_extract


DATA_VERSION = 5023


def scene():
    g = Grid(24, 16, 24)
    g.fill(0, 23, 0, 0, 0, 23, 'stone_bricks')
    # Isolated 1-wide straight stair flight (auto-extractable).
    for i in range(4):
        g.put(5, 1 + i, 4 + i, 'oak_stairs[facing=north]')
    # Isolated lamp post (auto-extractable).
    for y in range(1, 4):
        g.put(12, y, 12, 'oak_fence')
    g.put(12, 4, 12, 'lantern')
    # Non-isolated stair attached to a wall (must be skipped by auto extraction).
    for i in range(3):
        g.put(18, 1 + i, 4 + i, 'spruce_stairs[facing=north]')
    g.put(17, 2, 5, 'stone_bricks')
    return g


def accepted(out: Path, g: Grid, plan: dict) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    lite = out / '示例_24x16x24.litematic'
    full = dict(plan, size=[g.X, g.Y, g.Z], data_version=DATA_VERSION)
    g.save(lite, name='示例', data_version=DATA_VERSION, description='测试')
    report = {
        'schema': 'mcgen/2', 'title': '示例 结构审计', 'file': str(lite),
        'sha256': quality.digest(lite), 'ok': True, 'total': 1, 'passed': 1,
        'plan': full, 'checks': [{'id': 'A1', 'name': '格式校验', 'ok': True}],
    }
    (out / '审计报告.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')
    return lite


class StudioExtractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / 'delivery'
        self.g = scene()
        self.lite = accepted(self.out, self.g, {'brief': '测试题', 'origin': '原创'})

    def run_collect(self, plan, **kwargs):
        return studio_extract.collect(self.lite, plan, self.out, **kwargs)

    def test_registered_snapshot_and_importable_zip(self):
        plan = {'data_version': DATA_VERSION, 'candidates': [{
            'id': 'stairs.sample', 'name': '样本楼梯段', 'category': 'stairs',
            'box': [5, 5, 1, 4, 4, 7], 'tags': ['木质'],
        }]}
        res = self.run_collect(plan)
        self.assertEqual(res['count'], 1)
        self.assertEqual(res['path'], str(self.out / '候选构件.zip'))
        self.assertEqual(res['items'][0]['id'], 'stairs.sample')
        self.assertEqual(res['items'][0]['recipe_kind'], 'snapshot')
        with zipfile.ZipFile(res['path']) as zf:
            names = set(zf.namelist())
            self.assertEqual(names, {
                'library.json', 'catalog.json',
                'components/stairs.sample.json', 'previews/stairs.sample.png',
            })
            self.assertNotIn(str(self.out).encode(), zf.read('components/stairs.sample.json'))
        dest = self.out / '候选库'
        catalog.import_archive(res['path'], dest)
        lib = catalog.scan(dest)
        self.assertEqual(lib['id'], 'studio.candidates')
        self.assertEqual(len(lib['items']), 1)
        self.assertEqual(lib['items'][0]['status'], 'candidate')
        self.assertEqual(lib['items'][0]['category'], 'stairs')

    def test_recipe_must_instantiate_to_match_region(self):
        recipe = {'kind': 'stairs',
                  'params': {'steps': 3, 'width': 2, 'tread': 1, 'rail': False,
                             'landing': False, 'material': 'oak_planks'}}
        probe = {
            'id': 'stairs.parametric', 'name': '参数梯', 'version': '1.0.0',
            'category': 'stairs', 'tags': [], 'description': '测试',
            'status': 'candidate', 'minDataVersion': DATA_VERSION, 'maxDataVersion': DATA_VERSION,
            'recipe': recipe,
        }
        components.validate(probe)
        built = components.build(probe)
        # Place into an empty corner of the same grid.
        g = self.g
        origin = (2, 1, 14)
        for y in range(built.Y):
            for x in range(built.X):
                for z in range(built.Z):
                    if built.blocks[y, x, z]:
                        g.put(origin[0] + x, origin[1] + y, origin[2] + z,
                              built.palette[int(built.blocks[y, x, z])])
        g.save(self.lite, name='示例', data_version=DATA_VERSION, description='测试')
        (self.out / '审计报告.json').write_text(json.dumps({
            'ok': True, 'file': str(self.lite), 'sha256': quality.digest(self.lite),
            'checks': [{'id': 'A1', 'ok': True}], 'plan': {'data_version': DATA_VERSION},
        }), encoding='utf-8')
        box = [origin[0], origin[0] + built.X - 1, origin[1], origin[1] + built.Y - 1,
               origin[2], origin[2] + built.Z - 1]
        good = {'id': 'stairs.parametric', 'name': '参数梯', 'category': 'stairs', 'box': box, 'recipe': recipe}
        res = self.run_collect({'data_version': DATA_VERSION, 'candidates': [good]})
        self.assertEqual(res['count'], 1)
        self.assertEqual(res['items'][0]['recipe_kind'], 'stairs')
        bad = dict(good, id='stairs.wrong', recipe={'kind': 'stairs', 'params': {'steps': 9, 'width': 4}})
        res = self.run_collect({'data_version': DATA_VERSION, 'candidates': [good, bad]})
        self.assertEqual(res['count'], 1)
        self.assertEqual(len(res['skipped']), 1)
        self.assertIn('配方', res['skipped'][0]['reason'])

    def test_dedup_inside_pack_and_against_existing_candidate_library(self):
        spec = {'id': 'stairs.sample', 'name': '样本楼梯段', 'category': 'stairs',
                'box': [5, 5, 1, 4, 4, 7]}
        dup = dict(spec, id='stairs.sample.copy')
        res = self.run_collect({'data_version': DATA_VERSION, 'candidates': [spec, dup]})
        self.assertEqual(res['count'], 1)
        self.assertEqual(res['skipped'][0]['reason'], 'duplicate_candidate')
        # A candidate already in the local candidate library is not exported again.
        catalog.import_archive(res['path'], self.out / '候选库')
        before = (self.out / '候选构件.zip').read_bytes()
        res = self.run_collect({'data_version': DATA_VERSION, 'candidates': [spec]})
        self.assertEqual(res['count'], 0)
        self.assertIsNone(res['path'])
        self.assertEqual(res['skipped'][0]['reason'], 'duplicate_candidate')
        self.assertEqual((self.out / '候选构件.zip').read_bytes(), before)

    def test_auto_extracts_isolated_stairs_and_lamp_post(self):
        res = self.run_collect({'data_version': DATA_VERSION})
        self.assertEqual(res['count'], 2, res)
        ids = [i['id'] for i in res['items']]
        self.assertIn('stairs.auto.1', ids)
        self.assertIn('lighting.auto.2', ids)
        with zipfile.ZipFile(res['path']) as zf:
            lamp = json.loads(zf.read('components/lighting.auto.2.json'))
            self.assertEqual(lamp['category'], 'lighting')
            states = set(lamp['recipe']['params']['palette'])
            self.assertTrue(all(s == 'minecraft:air' or 'oak_fence' in s or 'lantern' in s for s in states))
            stair = json.loads(zf.read('components/stairs.auto.1.json'))
            self.assertEqual(stair['recipe']['params']['size'], [1, 4, 4])
            self.assertTrue(all(s == 'minecraft:air' or 'oak_stairs' in s
                                for s in stair['recipe']['params']['palette']))

    def test_requires_accepted_audit_and_matching_sha(self):
        valid = {'data_version': DATA_VERSION}
        (self.out / '审计报告.json').unlink()
        with self.assertRaises(ValueError):
            self.run_collect(valid)
        report = {
            'ok': False, 'file': str(self.lite), 'sha256': quality.digest(self.lite),
            'checks': [{'id': 'A1', 'ok': True}], 'plan': valid,
        }
        (self.out / '审计报告.json').write_text(json.dumps(report), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.run_collect(valid)
        report['ok'] = True
        report['sha256'] = '0' * 64
        (self.out / '审计报告.json').write_text(json.dumps(report), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.run_collect(valid)
        report['sha256'] = quality.digest(self.lite)
        report['file'] = 'other.litematic'
        (self.out / '审计报告.json').write_text(json.dumps(report), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.run_collect(valid)

    def test_cli_selects_single_id(self):
        plan = {'data_version': DATA_VERSION, 'candidates': [
            {'id': 'stairs.sample', 'name': '样本楼梯段', 'category': 'stairs', 'box': [5, 5, 1, 4, 4, 7]},
            {'id': 'lighting.post', 'name': '样本灯柱', 'category': 'lighting', 'box': [12, 12, 1, 4, 12, 12]},
        ]}
        plan_path = self.out / 'plan.json'
        plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding='utf-8')
        proc = subprocess.run(
            [sys.executable, str(S / 'studio_extract.py'), '--lite', str(self.lite),
             '--plan', str(plan_path), '--out', str(self.out), '--id', 'lighting.post'],
            capture_output=True, text=True, encoding='utf-8', check=True,
        )
        result = json.loads(proc.stdout)
        self.assertEqual(result['count'], 1)
        self.assertEqual([i['id'] for i in result['items']], ['lighting.post'])


if __name__ == '__main__':
    unittest.main()
