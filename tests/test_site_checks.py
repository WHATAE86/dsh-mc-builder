"""Straight approaches and requested garden zones are separate from global coverage."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
from mcgen import Grid, quality, audit


class SiteChecks(unittest.TestCase):
    def test_reachable_by_detour_but_six_block_wall_and_offset_stripe(self):
        g = Grid(35, 9, 40)
        g.fill(0,34,0,0,0,39,'stone')
        g.fill(10,20,1,5,10,15,'quartz_block')
        g.put(19,0,30,'gold_block')
        self.assertEqual(audit.walkability_audit(g,[[15,1,34]],[[15,1,5]])['unreached'],0)
        axis = dict(name='主殿',along='z',span=[5,34],feet_y=1,width=5,opening=[10,20],stripe=[30,'gold_block'])
        r = quality.entry_axes(g,[axis])
        self.assertEqual(r['problems'],2)
        self.assertEqual(r['samples'][0]['blocked'],30)
        self.assertEqual(r['samples'][1]['road']-r['samples'][1]['opening'],4)
        g.clear(13,17,1,4,10,15)
        g.put(19,0,30,'stone'); g.put(15,0,30,'gold_block')
        self.assertFalse(quality.entry_axes(g,[axis])['problems'])

    def test_transposed_even_portal_floor_and_headroom(self):
        g = Grid(20,6,10)
        g.fill(0,19,0,0,0,9,'stone')
        axis = dict(name='东门',along='x',span=[0,19],feet_y=1,width=4,opening=[3,6])
        self.assertFalse(quality.entry_axes(g,[axis])['problems'])
        g.put(7,2,3,'stone');g.put(8,0,6,'air')
        self.assertEqual(quality.entry_axes(g,[axis])['samples'][0]['blocked'],2)
        with self.assertRaises(ValueError):quality.entry_axes(g,[dict(axis,span=[-1,15])])

    def test_empty_zone_cannot_borrow_planting_from_next_zone(self):
        g = Grid(64,8,32)
        g.fill(0,63,0,0,0,31,'grass_block')
        g.fill(32,63,4,4,0,9,'oak_leaves')
        north = dict(name='北庭',rect=[0,31,0,31],ground_y=0,trees=True)
        south = dict(north,name='南庭',rect=[32,63,0,31])
        r = quality.garden_zones(g,[north,south])
        self.assertEqual(r['problems'],2)
        self.assertEqual(r['zones'][0]['bare'],1024)
        self.assertEqual({i['name'] for i in r['samples']},{'北庭'})
        self.assertFalse(quality.garden_zones(g,[south])['problems'])
        with self.assertRaises(ValueError):quality.garden_zones(g,[dict(north,rect=[0,65,0,31])])
