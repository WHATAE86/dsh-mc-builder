"""Tests for mcgen.components and the standalone meridian library."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'))

from mcgen import Grid, components as C  # noqa: E402

LIB = Path(__file__).resolve().parents[2] / 'mc-building-library'
LIB_READY = (LIB / 'library.json').is_file() and (LIB / 'catalog.json').is_file()
SKIP_LIB = unittest.skipUnless(
    LIB_READY, '独立库 mc-building-library 未拉取，跳过依赖库的集成用例')
ALLOWED_LIB_ENTRIES = {
    'library.json', 'catalog.json', 'components', 'previews', 'README.md', 'LICENSE',
}


def make_component(uid='test.item', kind='stairs', params=None, **kw):
    comp = {
        'id': uid, 'name': '测试构件', 'version': '1.0.0',
        'category': 'stairs', 'tags': ['原创'], 'description': '单元测试构件',
        'status': 'verified', 'minDataVersion': 4189, 'maxDataVersion': 5023,
        'recipe': {'kind': kind, 'params': {} if params is None else params},
    }
    comp.update(kw)
    return comp


@SKIP_LIB
class LibraryTests(unittest.TestCase):
    def test_library_root_contains_only_whitelisted_entries(self):
        self.assertEqual({p.name for p in LIB.iterdir()} - {'.git', '.gitattributes', '.mc-sync.json'}, ALLOWED_LIB_ENTRIES)
        self.assertEqual(list(LIB.rglob('*.py')), [])

    def test_library_metadata_and_catalog_integrity(self):
        meta = json.loads((LIB / 'library.json').read_text(encoding='utf-8'))
        self.assertEqual(meta['schema'], 1)
        self.assertEqual(meta['id'], 'meridian')
        idx = json.loads((LIB / 'catalog.json').read_text(encoding='utf-8'))
        self.assertEqual(idx['schema'], 1)
        items = idx['items']
        self.assertGreaterEqual(len(items), 12)
        comps = []
        for entry in items:
            self.assertRegex(entry['id'], r'^[a-z][a-z0-9._-]{0,63}$')
            raw = (LIB / 'components' / f"{entry['id']}.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry['sha256'])
            comp = json.loads(raw.decode('utf-8'))
            C.validate(comp)
            self.assertEqual(comp['id'], entry['id'])
            self.assertIn(comp['status'], ('verified', 'featured'))
            png = (LIB / 'previews' / f"{entry['id']}.png").read_bytes()
            self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertLessEqual(len(png), 512 * 1024)
            comps.append(comp)
        self.assertGreaterEqual(len({c['category'] for c in comps}), 8)
        self.assertEqual(len({c['category'] for c in comps}), len(C.CATEGORIES))
        self.assertIn('snapshot', {c['recipe']['kind'] for c in comps})
        self.assertGreaterEqual(len({c['recipe']['kind'] for c in comps}), 12)
        # Deterministic serialization matches stored bytes
        for comp in comps:
            self.assertEqual(C.dumps(comp),
                             (LIB / 'components' / f"{comp['id']}.json").read_bytes())
        self.assertTrue((LIB / 'README.md').is_file())
        self.assertTrue((LIB / 'LICENSE').is_file())

    def test_library_build_and_preview(self):
        idx = json.loads((LIB / 'catalog.json').read_text(encoding='utf-8'))
        for entry in idx['items']:
            comp = json.loads((LIB / 'components' / f"{entry['id']}.json").read_text(encoding='utf-8'))
            grid = C.build(comp)
            assert_grounded(self, grid, comp['id'])
            if comp['id'] == 'snapshot.courtyard':
                self.assertEqual((grid.X, grid.Y, grid.Z), (9,5,9))
                self.assertIn('water[level=0]', grid.get(2,1,2))
            if comp['id'] == 'entrances.portal':
                doors = [s for s in grid.palette if '_door[' in s]
                self.assertEqual(len(doors), 4)
                self.assertEqual(sum('hinge=left' in s for s in doors), 2)
            bb = grid.bbox()
            self.assertEqual(bb['min'], (0, 0, 0))
            self.assertGreater(grid.stats()['non_air'], 0)
            self.assertLessEqual(max(grid.X, grid.Y, grid.Z), C.MAX_DIM)
            png = C.preview(comp)
            self.assertTrue(png.startswith(b'\x89PNG'))
            self.assertLessEqual(len(png), 512 * 1024)


class ValidationTests(unittest.TestCase):
    def test_base_valid(self):
        C.validate(make_component())

    def test_bad_ids(self):
        for bad in ('../escape', 'Upper', '1abc', 'a' * 65, 'a..b', 12):
            with self.assertRaises(ValueError):
                C.validate(make_component(uid=bad))

    def test_field_whitelist(self):
        with self.assertRaises(ValueError):
            C.validate(make_component(code='os.system("echo x")'))
        with self.assertRaises(ValueError):
            C.validate({k: v for k, v in make_component().items() if k != 'tags'})

    def test_bad_enums_and_versions(self):
        for kw in ({'category': 'magical'}, {'status': 'trusted'},
                   {'version': '1.0'}, {'minDataVersion': 6000},
                   {'maxDataVersion': 100000}, {'tags': ['t'] * 13}):
            with self.assertRaises(ValueError):
                C.validate(make_component(**kw))

    def test_param_caps_and_code_injection(self):
        with self.assertRaises(ValueError):
            C.validate(make_component(kind='stairs', params={'steps': 999}))
        with self.assertRaises(ValueError):
            C.validate(make_component(kind='stairs', params={'rail': 1}))
        with self.assertRaises(ValueError):
            C.validate(make_component(kind='stairs', params={'__import__': 'os'}))
        with self.assertRaises(ValueError):
            C.validate(make_component(kind='__builtins__'))
        with self.assertRaises(ValueError):
            C.build(make_component(), steps=100)

    def test_all_kinds_default_min_max(self):
        for kind, specs in C.PARAM_SPECS.items():
            if specs.get('__data__'):
                continue
            for label, pick in (('default', lambda s: s['default']),
                                ('min', lambda s: s['min'] if s['type'] == 'int' else (False if s['type'] == 'bool' else s['choices'][0])),
                                ('max', lambda s: s['max'] if s['type'] == 'int' else (True if s['type'] == 'bool' else s['choices'][-1]))):
                params = {k: pick(s) for k, s in specs.items()}
                comp = make_component(kind=kind, params=params)
                grid = C.build(comp)
                bb = grid.bbox()
                self.assertEqual(bb['min'], (0, 0, 0), (kind, label))
                self.assertGreater(grid.stats()['non_air'], 0, (kind, label))
                self.assertLessEqual(max(grid.X, grid.Y, grid.Z), C.MAX_DIM)

    def test_snapshot_limits(self):
        big = make_component(kind='snapshot', params={
            'size': [C.MAX_DIM, C.MAX_DIM, C.MAX_DIM],
            'palette': ['minecraft:stone_bricks'],
            'blocks': [[0, 0, 0, 1]],
        })
        with self.assertRaises(ValueError):
            C.validate(big)
        bad_state = make_component(kind='snapshot', params={
            'size': [2, 2, 2], 'palette': ['minecraft:stone_bricks;rm -rf /'],
            'blocks': [[0, 0, 0, 1]],
        })
        with self.assertRaises(ValueError):
            C.validate(bad_state)
        good = make_component(kind='snapshot', params={
            'size': [3, 3, 3], 'palette': ['minecraft:stone_bricks'],
            'blocks': [[1, 1, 1, 1]],
        })
        C.validate(good)
        self.assertEqual(C.build(good).get(0, 0, 0), 'minecraft:stone_bricks')


class BuildPlaceExtractTests(unittest.TestCase):
    def test_place_and_bounds_protection(self):
        comp = make_component(kind='lantern_post')
        local = C.build(comp)
        world = Grid(20, 20, 20)
        res = C.place(world, comp, (3, 4, 5))
        self.assertTrue(res['ok'])
        self.assertEqual(res['placed'], local.stats()['non_air'])
        self.assertEqual(res['position'], [3, 4, 5])
        before = world.blocks.copy()
        bad = C.place(world, comp, (18, 0, 0))
        self.assertFalse(bad['ok'])
        self.assertEqual(bad['message'], 'out_of_bounds')
        self.assertTrue((world.blocks == before).all(), 'out-of-bounds write occurred')
        self.assertFalse(C.place(world, comp, (-1, 0, 0))['ok'])

    def test_place_overrides(self):
        comp = make_component(kind='stairs')
        small = C.build(comp, steps=3)
        world = Grid(12, 12, 12)
        res = C.place(world, comp, (1, 1, 1), steps=3)
        self.assertEqual(res['size'], [small.X, small.Y, small.Z])
        self.assertEqual(res['placed'], small.stats()['non_air'])

    def test_extract_roundtrip_and_no_personal_data(self):
        world = Grid(9, 5, 9)
        world.fill(2, 6, 0, 0, 2, 6, 'minecraft:stone_bricks')
        world.put(4, 1, 4, 'minecraft:lantern')
        world.put(0, 0, 0, 'minecraft:grass_block')  # outside box
        cand = C.extract(world, (2, 6, 0, 1, 2, 6), id='my.snap',
                         name='我的提炼', category='decorations',
                         data_version=5023, tags=('测试',))
        self.assertEqual(cand['status'], 'candidate')
        C.validate(cand)
        self.assertEqual(set(cand), C.FIELDS)
        self.assertEqual(cand['recipe']['kind'], 'snapshot')
        rebuilt = C.build(cand)
        self.assertEqual(rebuilt.bbox()['min'], (0, 0, 0))
        self.assertEqual(rebuilt.get(2, 1, 2), 'minecraft:lantern')
        self.assertEqual(rebuilt.count('minecraft:grass_block'), 0)
        self.assertEqual(rebuilt.stats()['non_air'], 26)

    def test_preview_size_cap(self):
        comp = make_component(kind='watch_tower', category='towers',
                              params={'size': 10, 'height': 24})
        png = C.preview(comp)
        self.assertTrue(png.startswith(b'\x89PNG'))
        self.assertLessEqual(len(png), 512 * 1024)


def assert_grounded(testcase, grid, label):
    """Every occupied voxel must be face-connected to a y=0 ground block."""
    coords = set(zip(*np.nonzero(grid.blocks)))  # (y, x, z)
    testcase.assertTrue(coords, f'{label}: empty grid')
    ground = {c for c in coords if c[0] == 0}
    testcase.assertTrue(ground, f'{label}: nothing touches y=0')
    seen = set(ground)
    stack = list(ground)
    while stack:
        y, x, z = stack.pop()
        for dy, dx, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0),
                           (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            nb = (y + dy, x + dx, z + dz)
            if nb in coords and nb not in seen:
                seen.add(nb)
                stack.append(nb)
    floating = sorted(coords - seen)[:10]
    testcase.assertEqual(len(seen), len(coords),
                         f'{label}: floating voxels (y,x,z)={floating}')


class StructuralTests(unittest.TestCase):
    def test_stairs_are_open_riser_walkable_and_clear(self):
        comp = make_component('test.open_stairs', 'stairs',
                              {'steps': 6, 'width': 3, 'tread': 2,
                               'rail': True, 'landing': True, 'stringer': True})
        grid = C.build(comp)
        corridor = list(range(1, grid.X - 1))  # rails/stringers live at side columns
        inner = corridor[1:-1]                 # open span between under-tread cleats
        center_x = corridor[len(corridor) // 2]
        self.assertEqual(len(corridor), comp['recipe']['params']['width'])
        prev_zs = None
        for i in range(6):
            tread_zs = sorted(z for z in range(grid.Z)
                              if grid.get(center_x, i, z) != 'minecraft:air')
            self.assertGreaterEqual(len(tread_zs), 2, f'step {i} has no full tread')
            if prev_zs is not None:
                self.assertEqual(tread_zs[0], prev_zs[-1] + 1,
                                 f'step {i} is not z-adjacent to previous step')
            prev_zs = tread_zs
            for z in tread_zs:
                for x in inner:
                    for y in range(i):       # open underside, no solid wedge
                        self.assertEqual(grid.get(x, y, z), 'minecraft:air',
                                         f'blocked underside at {(x, y, z)}')
                for x in corridor:
                    for y in (i + 1, i + 2):  # headroom and no rails in corridor
                        self.assertEqual(grid.get(x, y, z), 'minecraft:air',
                                         f'blocked passage at {(x, y, z)}')
        assert_grounded(self, grid, 'open-riser stairs')

    def test_stairs_variants_grounded_and_clear(self):
        for rail, landing, stringer in ((False, False, False),
                                        (True, False, True),
                                        (False, True, True),
                                        (True, True, False)):
            comp = make_component('test.variant', 'stairs',
                                  {'steps': 4, 'width': 2, 'tread': 1,
                                   'rail': rail, 'landing': landing,
                                   'stringer': stringer})
            grid = C.build(comp)
            assert_grounded(self, grid, f'stairs {rail}/{landing}/{stringer}')
            corridor = list(range(1, grid.X - 1))
            for i in range(4):
                for x in corridor:
                    self.assertIn('_stairs[facing=south,half=bottom', grid.get(x, i, i))
                    # The tight component bbox omits air above the last steps.
                    for y in range(i + 1, min(grid.Y, i + 3)):
                        self.assertEqual(grid.get(x, y, i), 'minecraft:air')

    def test_all_parametric_components_are_grounded(self):
        for kind, specs in C.PARAM_SPECS.items():
            if specs.get('__data__'):
                continue
            for label, params in (('default', {}),
                                  ('compact', {k: (s['min'] if s['type'] == 'int'
                                                   else (False if s['type'] == 'bool'
                                                         else s['choices'][0]))
                                               for k, s in specs.items()})):
                comp = make_component(uid=f'test.{kind}', kind=kind, params=params)
                grid = C.build(comp)
                assert_grounded(self, grid, f'{kind}/{label}')


if __name__ == '__main__':
    unittest.main()
