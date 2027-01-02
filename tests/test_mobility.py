"""Regression checks for anchored islands and registered, jump-free approaches."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
from mcgen import Grid, audit, mobility, quality, validate_litematic
import example_house


def route(g, *points):
    return mobility.no_jump_routes(g, [dict(name='登岛', points=points)])


class Islands(unittest.TestCase):
    def test_box_does_not_exempt_roots_wall_tower_and_singletons(self):
        g = Grid(24, 24, 15).fill(0, 23, 0, 0, 0, 14, 'stone')
        g.fill(1, 12, 8, 10, 1, 12, 'stone').fill(17, 22, 9, 10, 2, 7, 'stone')
        g.fill(2, 2, 4, 6, 2, 2, 'stone').put(13, 11, 5, 'stone')  # diagonal
        g.fill(3, 10, 12, 15, 3, 3, 'stone').fill(4, 7, 14, 20, 6, 9, 'stone')
        boxes = [[0, 23, 1, 23, 0, 14]]
        anchors = [[1, 8, 1], [17, 9, 2]]
        self.assertTrue(audit.attachment_audit(g, boxes)['ok'])  # old opt-out behaviour
        r = mobility.anchored_attachment(g, boxes, anchors)
        self.assertEqual((r['grounded'], r['allowed_floating'], r['problems']), (1, 2, 4))
        self.assertEqual(sorted(i['size'] for i in r['samples']), [1, 3, 32, 112])
        self.assertEqual(r['detached_blocks'], 148)
        g.put(2, 7, 2, 'stone').put(13, 10, 5, 'stone')
        g.put(3, 11, 3, 'stone').fill(4, 4, 11, 13, 6, 6, 'stone')
        self.assertTrue(mobility.anchored_attachment(g, boxes, anchors)['ok'])
        self.assertEqual(mobility.anchored_attachment(g, boxes, anchors[:1])['detached_blocks'], 72)

    def test_whole_extent_real_anchors_and_no_fluid_bridges(self):
        g = Grid(6, 5, 3).fill(0, 5, 2, 2, 0, 0, 'stone')
        boxes = [[0, 5, 1, 4, 0, 2]]
        anchor = [[0, 2, 0]]
        r = mobility.anchored_attachment(g, [[0, 4, 1, 4, 0, 2]], anchor)
        self.assertEqual(r['samples'][0]['kind'], 'outside_floating_box')
        for state in ('water', 'lava', 'cave_air', 'void_air', 'air'):
            g.put(3, 2, 0, state)
            r = mobility.anchored_attachment(g, boxes, anchor + [[3, 2, 0]])
            self.assertEqual(r['problems'], 2)
            self.assertEqual(r['samples'][0]['kind'], 'missing_anchor')
        for invalid in ([], anchor * 2, [[-1, 2, 0]], [[0, 0, 0]], [[True, 2, 0]]):
            with self.assertRaises(ValueError):
                mobility.anchored_attachment(g, boxes, invalid)

    def test_isolated_cells_above_sample_limit_are_counted(self):
        g = Grid(25, 5, 25)
        g.blocks[2, ::2, ::2] = g.state_id('stone')
        r = mobility.anchored_attachment(g, [[0, 24, 1, 4, 0, 24]], [[0, 2, 0]])
        self.assertEqual((r['problems'], len(r['samples'])), (168, 40))


class NoJump(unittest.TestCase):
    def test_full_riser_fails_both_ways_even_if_c6_or_detour_works(self):
        g = Grid(7, 7, 3).fill(0, 6, 0, 0, 0, 2, 'stone').put(3, 1, 1, 'stone')
        a, b = [0, 1, 1], [6, 1, 1]
        self.assertEqual(audit.walkability_audit(g, [a], [b])['unreached'], 0)
        for start, end in ((a, b), (b, a), ([3, 2, 1], b)):
            self.assertEqual(route(g, start, end)['samples'][0]['kind'], 'step_or_gap')
        self.assertFalse(route(g, a, [0, 1, 0], [6, 1, 0], b)['problems'])
        g.clear(3, 3, 0, 1, 1, 1)
        self.assertTrue(route(g, a, b)['problems'])

    def test_stair_facing_and_multiple_steps_on_both_axes(self):
        for facing, (dx, dz) in mobility._FACING.items():
            g = Grid(7, 8, 7)
            points = [[3 + i*dx, y, 3 + i*dz] for i, y in zip(range(-2, 3), (1, 2, 3, 4, 4))]
            for i, (x, y, z) in enumerate(points):
                g.put(x, y - 1, z, 'stone' if i in (0, 4) else f'oak_stairs[facing={facing}]')
            self.assertFalse(route(g, *points)['problems'])
            self.assertFalse(route(g, points[-1], points[0])['problems'])
            g.put(3, 2, 3, 'oak_stairs[facing=' + ('west' if dx == 1 else 'east') + ']')
            self.assertTrue(route(g, points[0], points[-1])['problems'])
            self.assertTrue(route(g, points[-1], points[0])['problems'])

    def test_exact_slab_feet_liquids_and_transition_headroom(self):
        g = Grid(4, 6, 1).put(0, 0, 0, 'stone').put(1, 1, 0, 'oak_slab[type=bottom]')
        g.put(2, 1, 0, 'oak_slab[type=top]').put(3, 1, 0, 'oak_slab[type=double]')
        a, b, c = [0, 1, 0], [1, 1.5, 0], [3, 2, 0]
        self.assertFalse(route(g, a, b, c)['problems'])
        self.assertFalse(route(g, c, a)['problems'])
        self.assertEqual(route(g, a, [1, 2, 0])['samples'][0]['kind'], 'wrong_feet')
        self.assertTrue(route(g, [1, 2, 0], c)['problems'])
        g.put(0, 3, 0, 'stone')  # standing fits but stepping up hits the lintel
        for start, end in ((a, c), (c, a)):
            self.assertEqual(route(g, start, end)['samples'][0]['kind'], 'headroom')
        g.put(0, 3, 0, 'oak_slab[type=top]')
        self.assertFalse(route(g, a, c)['problems'])
        for state in ('lantern', 'water', 'iron_door[open=false]', 'stone'):
            g.put(2, 3, 0, state)
            self.assertTrue(route(g, a, c)['problems'])

    def test_stair_high_tread_touches_previous_lintel(self):
        g = Grid(3, 6, 1).put(0, 0, 0, 'stone').put(1, 1, 0, 'oak_stairs[facing=east]')
        g.put(2, 1, 0, 'stone').put(0, 3, 0, 'oak_slab[type=top]')
        a, b = [0, 1, 0], [2, 2, 0]
        for start, end in ((a, b), (b, a)):
            self.assertEqual(route(g, start, end)['samples'][0]['kind'], 'headroom')
        g.put(0, 3, 0, 'air').put(0, 4, 0, 'stone')
        self.assertFalse(route(g, a, b)['problems'])

    def test_reject_invalid_coordinates_and_diagonal_shortcuts(self):
        g = Grid(4, 5, 5)
        for end in ([0, 2, 0], [1, 2, 1], [4, 1, 0], [2, 1.1, 0], [2, -1, 0]):
            with self.assertRaises(ValueError):
                route(g, [0, 1, 0], end)


class Replay(unittest.TestCase):
    def test_only_opted_in_checks_replay_against_the_saved_grid(self):
        g, plan = example_house.scene()
        g.put(1, 11, 1, 'stone').put(1, 13, 1, 'stone').put(16, 5, 5, 'stone')
        plan.update(size=list(example_house.SIZE), data_version=5023,
                    floating=[[0, 4, 8, 20, 0, 4]], floating_reason='两座独立浮岛')
        old = {r['id']: r for r in quality.inspect_model(g, plan)}
        self.assertNotIn('C10', old)
        self.assertTrue(old['B5']['ok'] and old['C6']['ok'])
        plan.update(floating_anchors=[[1, 11, 1]],
                    no_jump_routes=[dict(name='主路', points=[[16, 5, 3], [16, 5, 10]])])
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'audit.litematic'
            g.save(file, name='test', data_version=5023)
            fmt = validate_litematic(file, data_version=5023, expected_size=plan['size'])
            g.put(16, 5, 5, 'air').put(1, 13, 1, 'air')
            for interior in (True, False):
                actual = {r['id']: r for r in quality.replay(file, fmt, plan, interior)}
                json.dumps(actual, allow_nan=False)
                self.assertFalse(actual['B5']['ok'] or actual['C10']['ok'])
                self.assertTrue(all(c['ok'] for c in quality.inspect_model(g, plan, interior)
                                    if c['id'] in ('B5', 'C10')))
