"""Regression tests for the playable Meridian Court reference."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'))
from mcgen import atelier, audit
from mcgen.grid import AIR, Grid


class AcademyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.plan = atelier.academy()

    def test_deterministic_and_serializable(self):
        g, plan = atelier.academy()
        self.assertEqual(json.loads(json.dumps(plan)), self.plan)
        self.assertEqual(len(plan['views']), 3)
        self.assertEqual(g.palette, self.g.palette)
        self.assertTrue((g.blocks == self.g.blocks).all())

    def test_halls_and_density(self):
        halls = self.plan['buildings']
        for hall in halls:
            self.assertGreater(hall['footprint_y'][0], self.plan['ground_y'])
        report = audit.building_audit(self.g, halls)
        self.assertTrue(report['ok'], report['samples'])
        self.assertEqual(report['non_rect_buildings'], 3)
        density = audit.building_density_audit(self.g, halls, ground_y=self.plan['ground_y'])
        self.assertTrue(density['ok'], density['samples'])
        self.assertGreaterEqual(density['built_ratio'], .4)

    def test_access_and_open_arch_clearance(self):
        p = self.plan
        self.assertEqual(len(p['seeds']), 1)
        self.assertEqual(len({tuple(t) for t in p['targets']}), 12)
        report = audit.walkability_audit(self.g, p['seeds'], p['targets'])
        self.assertEqual(report['unreached'], 0, report['samples'])
        # C8 checks door blocks, not open arches. Verify both jambs, the
        # five-wide opening and its approach independently of the flood.
        for x, z, dx, dz in [(35, 26, 0, 1), (20, 42, 1, 0), (50, 42, -1, 0)]:
            for side in (-3, 3):
                self.assertNotEqual(self.g.get(x+side*dz, 2, z+side*dx), AIR)
            for depth in range(-1, 4):
                for side in range(-2, 3):
                    for y in range(2, 5):
                        self.assertEqual(self.g.get(x+side*dz+dx*depth, y, z+side*dx+dz*depth), AIR)

    def test_support_and_integrity(self):
        g = self.g
        roofs = audit.support_audit(g, audit.mask_for_states(g, self.plan['roofs']))
        self.assertGreater(roofs['cells'], 0)
        self.assertEqual(roofs['unsupported'], 0, roofs['samples'])
        for check in (audit.attachment_audit, audit.orientation_audit, audit.stair_audit, audit.entrance_audit):
            with self.subTest(check=check.__name__):
                report = check(g)
                self.assertEqual(report['problems'], 0, report['samples'])
        for hanging, state in [(True, atelier._HANG), (False, atelier._LAMP)]:
            mask = audit.mask_for_states(g, [state])
            self.assertTrue(mask.any())
            for y, x, z in zip(*mask.nonzero()):
                self.assertNotEqual(g.get(x, y + (1 if hanging else -1), z), AIR)

    def test_reuse_at_another_elevation(self):
        g = Grid(25, 32, 25)
        bay = atelier.Bay(12, 12, 7, 12, 9, dome=True)
        hall = atelier.pavilion(g, 'Study', [bay], facing='north', ground_y=4)
        self.assertEqual(hall['box'], [5, 19, 4, 29, 3, 19])
        self.assertEqual(g.get(12, 5, 5), AIR)
        self.assertNotEqual(g.get(12, 5, 19), AIR)
        with self.assertRaises(ValueError):
            atelier.pavilion(g, 'Too tall', [bay], facing='east', ground_y=10)


if __name__ == '__main__':
    unittest.main()
