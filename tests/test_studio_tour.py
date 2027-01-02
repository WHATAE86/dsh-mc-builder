"""End-to-end offline walk checks on real, locally written projections."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

S = Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'
sys.path.insert(0, str(S))
from mcgen import Grid, quality
import studio_tour as T


def station(x, y=1, z=3):
    return {'name': '站点'+str(x), 'feet': [x,y,z], 'target': [8,3,9]}


class StudioTourTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.delivery, self.output = self.base/'交付', self.base/'巡检'

    def projection(self):
        self.grid = Grid(20, 9, 18)
        self.grid.fill(0,19,0,0,0,17,'stone')
        self.grid.fill(2,9,1,5,9,12,'bricks')
        self.plan = dict(ground_y=0, seeds=[[2,1,3]], interior=False,
                         buildings=[dict(name='小楼', box=[2,9,1,5,9,12])])

    def save(self):
        self.delivery.mkdir(exist_ok=True)
        g = self.grid
        lite = self.delivery/'主投影.litematic'
        g.save(lite, name='小楼', data_version=5023)
        plan = dict(self.plan, size=[g.X,g.Y,g.Z], data_version=5023)
        # Deliberately stale absolute path and false audit metrics: use actual local bytes.
        quality.store(self.delivery/'审计报告.json', dict(schema='mcgen/2', file='X:\\old\\'+lite.name,
                      plan=plan, checks=[dict(id='E10', data={'built_ratio':1})], sha256=quality.digest(lite)))
        return lite

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', *args], capture_output=True,
                                encoding='utf-8', cwd=self.base)
        self.assertEqual(result.returncode, code, result.stdout+result.stderr)
        return result.stdout

    def test_real_example_house_cli_and_contact_sheet(self):
        self.assertIn('DEMO OK', self.cli(S/'example_house.py', '--out', self.delivery))
        result = self.cli(S/'studio_tour.py', '--delivery', self.delivery, '--out', self.output)
        report, im = T._previous(self.output)
        self.assertTrue(json.loads(result)['ok'])
        self.assertEqual(report['sha256'], quality.digest(next(self.delivery.glob('*.litematic'))))
        self.assertEqual(report['audit_sha256'], quality.digest(self.delivery/'审计报告.json'))
        self.assertEqual({p.name for p in self.output.iterdir()}, {T.REPORT, T.IMAGE})
        self.assertEqual(report['mode'], 'auto')
        self.assertEqual(report['route']['unreached'], 0)
        self.assertEqual(report['stops'][0]['eye'], [16.5,6.62,3.5])
        self.assertTrue(any(s['feet'][1] == 11 for s in report['stops']))
        self.assertTrue(any('地标' in s['name'] for s in report['stops']))
        self.assertGreater(np.asarray(im.crop(T._tile(0, False))).std(), 10)
        self.assertLess(im.width, 1000)

    def test_auto_landmark_uses_reachable_side_without_moving_explicit_stops(self):
        self.projection()
        self.grid.fill(10,10,1,6,0,17,'stone')
        choice=station(14);choice['alternatives']=[[6,1,3]]
        route=T._inspect(self.grid,[2,1,3],[choice],None)
        self.assertEqual(choice['feet'],[6,1,3])
        self.assertEqual((route['targets'],route['unreached']),(1,0))
        explicit=station(14)
        T._inspect(self.grid,[2,1,3],[explicit],None)
        self.assertFalse(explicit['ok'])

    def test_actual_floor_headroom_and_reachability(self):
        self.projection()
        self.grid.put(4,0,3,'air')
        self.grid.put(5,2,3,'stone')
        self.grid.put(6,0,3,'oak_slab[type=bottom]')
        self.grid.fill(10,10,1,6,0,17,'stone')
        self.save()
        stops = self.base/'路线.json'
        quality.store(stops, dict(stops=[station(x) for x in (4,5,6,12,-1)]))
        self.cli(S/'studio_tour.py', '--delivery', self.delivery, '--out', self.output,
                 '--stops', stops, code=1)
        report, _ = T._previous(self.output)
        self.assertFalse(report['ok'])
        hole, ceiling, slab, sealed, outside = report['stops']
        self.assertFalse(hole['supported'])
        self.assertFalse(ceiling['clearance'])
        self.assertTrue(slab['ok'])
        self.assertEqual(slab['eye'], [6.5,2.12,3.5])
        self.assertTrue(sealed['supported'] and sealed['clearance'])
        self.assertFalse(sealed['reachable'])
        self.assertFalse(outside['ok'])

    def test_comparison_reuses_prior_current_pixels_and_flags_new_obstruction(self):
        self.projection()
        self.save()
        first = T.tour(self.delivery, self.output, stops=[station(3)])
        self.grid.fill(2,9,1,5,9,12,'diamond_block')
        self.save()
        second = T.tour(self.delivery, self.base/'b', previous=self.output)
        self.assertEqual(first['stops'], second['stops'])
        self.assertEqual(second['previous']['sha256'], first['sha256'])
        self.assertNotEqual(first['sha256'], second['sha256'])
        self.grid.put(3,1,3,'stone')
        self.save()
        third = T.tour(self.delivery, self.base/'c', previous=self.base/'b')
        self.assertFalse(third['ok'])
        self.assertEqual(third['stops'][0]['eye'], first['stops'][0]['eye'])

        def frame(folder, compare, left=False):
            with Image.open(folder/T.IMAGE) as sheet:
                tile = sheet.crop(T._tile(0,compare,left))
                return np.asarray(tile)[24:T.HEIGHT].copy()
        a = frame(self.output, False)
        b = frame(self.base/'b', True)
        self.assertFalse(np.array_equal(a, b))
        np.testing.assert_array_equal(a, frame(self.base/'b', True, True))
        np.testing.assert_array_equal(b, frame(self.base/'c', True, True))

    def test_inputs_and_integrity(self):
        self.projection()
        lite = self.save()
        for bad in ([], [station(i) for i in range(9)], [station(1.1)], [station(True)],
                    [dict(station(1), target=[0,float('nan'),1])], [station(3)]*2):
            with self.subTest(stops=bad), self.assertRaises(ValueError):
                T.tour(self.delivery, self.output, stops=bad)
        first = T.tour(self.delivery, self.output, stops=[station(3)])
        with self.assertRaisesRegex(ValueError, '复用'):
            T.tour(self.delivery, self.base/'b', stops=[station(4)], previous=self.output)
        first['stops'][0]['target'][1] += 1
        quality.store(self.output/T.REPORT, first)
        with self.assertRaisesRegex(ValueError, '机位'):
            T.tour(self.delivery, self.base/'b', previous=self.output)
        (self.output/T.IMAGE).write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, '摘要'):
            T.tour(self.delivery, self.base/'b', previous=self.output)
        lite.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, '主投影'):
            T.tour(self.delivery, self.base/'b')

    def test_replace_protects_other_files_and_failed_rerenders(self):
        self.projection()
        self.save()
        old = T.tour(self.delivery, self.output, stops=[station(3)])
        note = self.output/'保留.txt'
        note.write_bytes(b'keep')
        with self.assertRaises(ValueError):
            T.tour(self.delivery, self.output)
        with self.assertRaises(ValueError):
            T.tour(self.delivery, self.output, previous=self.output, replace=True)
        with patch.object(T.render, 'render_perspective', side_effect=OSError), self.assertRaises(OSError):
            T.tour(self.delivery, self.output, stops=[station(4)], replace=True)
        self.assertEqual(T._previous(self.output)[0], old)
        T.tour(self.delivery, self.output, stops=[station(4)], replace=True)
        self.assertEqual(T._previous(self.output)[0]['stops'][0]['feet'], [4,1,3])
        self.assertEqual(note.read_bytes(), b'keep')
        (self.output/T.REPORT).write_bytes(b'{}')
        with self.assertRaises(ValueError):
            T.tour(self.delivery, self.output, replace=True)

    def test_density_diagnostics_are_not_an_aesthetic_gate(self):
        self.projection()
        self.grid = Grid(64, 10, 64)
        self.grid.fill(0,63,0,0,0,63,'grass_block')
        self.grid.fill(2,49,1,6,8,10,'stone')
        for x in range(2,50,4):
            self.grid.put(x,3,8,'glass')
            self.grid.put(x,3,10,'glass')
        self.plan['buildings'] = [dict(name='长廊', box=[2,49,1,6,8,10])]
        self.save()
        result = T.tour(self.delivery, self.output, stops=[station(3)])
        self.assertTrue(result['ok'])
        metrics = result['metrics']
        self.assertEqual(metrics['longest_wall'], 48)
        self.assertEqual(metrics['repeated_facades'][0]['period'], 4)
        self.assertEqual(metrics['clearest_32']['clear'], 1024)
        self.assertLess(metrics['built_ratio'], .1)
        self.assertGreaterEqual(len(result['suggestions']), 3)


if __name__ == '__main__':
    unittest.main()
