"""Offline planning and read-only comparison with synthetic main projections."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
from mcgen import Grid
import studio_site as site


def sample():
    return dict(size=[8,6,5], ground_y=0, zones=[
        dict(id='hall', name='厅', kind='building', rect=[0,3,0,4], max_y=4),
        dict(id='walk', name='路', kind='road', rect=[4,7,0,4])],
        interfaces=[{'from':'hall', 'to':'walk', 'at':[3,1,2], 'axis':'x', 'group':'main'}])


class Site(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lite = self.root/'project.litematic'
        self.grid = Grid(8,6,5)
        self.grid.fill(0,7,0,0,0,4,'grass_block')

    def test_order_clipping_and_protected_void(self):
        plan = sample()
        plan['zones'].insert(0, dict(id='site', name='林地', kind='nature', rect=[0,7,0,4]))
        plan['zones'][1]['rect'][2] = 1
        plan['zones'].extend([
            dict(id='park', name='花园', kind='garden', polygon=[[1,1],[2,1],[2,2],[1,2]]),
            dict(id='empty', name='留白', kind='reserve', rect=[1,1,2,2])])
        before = json.dumps(plan)
        owners, r = site.layout(plan)
        self.assertTrue(r['ok'], r)
        self.assertEqual(json.dumps(plan), before)
        self.assertEqual(owners.shape, (5,8))
        self.assertEqual([s['area'] for s in r['zones']], [4,12,20,3,1])
        self.assertEqual(r['zones'][3]['overlap'], 4)
        self.assertEqual(r['zones'][4]['max_y'], 0)
        plan['zones'].append(dict(id='override', name='扩建', kind='building', rect=[0,1,2,2]))
        owners, r = site.layout(plan)
        self.assertFalse(r['ok'])
        self.assertEqual(owners[2,1], 5)
        self.assertEqual(owners[2,0], 6)

    def test_unassigned_is_not_reserve_and_axis_is_checked(self):
        plan = sample()
        plan['zones'][0]['rect'][2] = 1
        _, r = site.layout(plan)
        self.assertTrue(r['ok'])
        self.assertEqual(r['unassigned'], 4)
        self.assertTrue(r['warnings'])
        self.assertEqual(r['interfaces'][0]['neighbor'], [4,1,2])
        plan['interfaces'].append({'from':'walk','to':'hall','at':[4,1,3],'group':'main'})
        _, r = site.layout(plan)
        self.assertIn('偏离共用轴线', r['errors'][0])
        plan['interfaces'][1]['at'] = [7,1,2]
        self.assertIn('邻接', site.layout(plan)[1]['errors'][0])

    def test_invalid_input_never_guesses_coordinates(self):
        z = sample()['zones'][0]
        for bad in (dict(size=[0,5,8]), dict(ground_y=True), dict(zones=[z,z]),
                    dict(zones=[dict(z,max_y=6)]), dict(zones=[dict(z,rect=[-1,4,0,4])]),
                    dict(zones=[dict(z,rect=[False,4,0,4])]), dict(zones=[dict(z,kind='other')]),
                    dict(boundary=[[0,0],[1,1],[2,2]]), dict(interfaces=[{'from':'hall','to':'walk'}])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                site.layout(dict(sample(), **bad))
        for position, g in (((3,0,0), self.grid), ((0,0,0), Grid(7,6,5))):
            g.save(self.lite, position=position)
            with self.assertRaisesRegex(ValueError, '原点'):
                site.run(sample(), self.root, self.lite)
        self.assertFalse((self.root/'site.json').exists())

    def test_concave_bay_and_protected_caps_read_only(self):
        plan = sample()
        plan['boundary'] = [[0,0],[7,0],[7,4],[6,4],[6,1],[4,1],[4,4],[0,4]]
        plan['zones'].extend([
            dict(id='sky',name='天空',kind='sky',rect=[6,7,3,4],max_y=-1),
            dict(id='off',name='禁建',kind='forbidden',rect=[0,1,0,1]),
            dict(id='quiet',name='留白',kind='reserve',rect=[2,2,0,0])])
        self.grid.clear(6,7,0,0,3,4)
        self.grid.put(5,5,3,'cave_air')
        self.grid.save(self.lite)
        r = site.run(plan, self.root, self.lite)
        self.assertTrue(r['ok'], r)
        self.assertEqual(r['outside'], 3)
        self.assertEqual(r['violations'], [])
        self.assertEqual(r['plan_sha256'], hashlib.sha256(json.dumps(
            plan, ensure_ascii=False, sort_keys=True, separators=(',',':')).encode()).hexdigest())
        locations = dict(boundary=[5,2,3], sky=[7,0,4], off=[1,3,0], quiet=[2,1,0], hall=[2,5,3])
        for xyz in locations.values():
            self.grid.put(*xyz, 'stone')
        self.grid.save(self.lite)
        before = self.lite.read_bytes()
        r = site.run(plan, self.root, self.lite, replace=True)
        self.assertFalse(r['ok'])
        self.assertEqual(r['sha256'], hashlib.sha256(before).hexdigest())
        self.assertEqual(before, self.lite.read_bytes())
        self.assertEqual({v['id']: v['at'] for v in r['violations']}, locations)
        self.assertEqual(json.loads((self.root/'site.json').read_text(encoding='utf-8')), r)
        self.assertEqual(hashlib.sha256((self.root/'site.png').read_bytes()).hexdigest(), r['image_sha256'])
        with Image.open(self.root/'site.png') as img:
            self.assertEqual(img.size[0], 1320)
            img.verify()

    def test_cli_and_safe_updates(self):
        f = self.root/'input.json'
        f.write_text(json.dumps(sample()), encoding='utf-8')
        args = ['--plan',str(f),'--out',str(self.root)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(site.main(args), 0)
            self.grid.put(4,2,2,'stone')
            self.grid.save(self.lite)
            self.assertEqual(site.main(args+['--lite',str(self.lite),'--replace']), 1)
        summary = self.root/'site.json'
        report = json.loads(summary.read_text(encoding='utf-8'))
        self.assertIn('[4, 1, 2]', report['errors'][0])
        with self.assertRaises(ValueError):
            site.run(sample(), self.root)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            site.main(['--plan',str(summary),'--out',str(self.root),'--replace'])
        self.assertEqual(exc.exception.code, 2)
        (self.root/'site.png').write_bytes(b'other data')
        with self.assertRaises(ValueError):
            site.run(sample(), self.root, replace=True)
        self.assertEqual((self.root/'site.png').read_bytes(), b'other data')


if __name__ == '__main__':
    unittest.main()
