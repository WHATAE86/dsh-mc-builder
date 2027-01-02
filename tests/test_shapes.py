import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "mc-structure-builder" / "scripts"))

from mcgen import Grid, audit, shapes
from mcgen.grid import AIR, parse_state


class StaircaseTests(unittest.TestCase):
    def test_rails_stay_outside_both_flight_and_landing(self):
        for facing, (dx, dz) in shapes.DIRECTIONS.items():
            with self.subTest(facing=facing):
                g = Grid(15, 9, 15)
                g.fill(0, 14, 0, 0, 0, 14, "stone")
                g.fill(7, 9, 4, 5, 7, 9, "stone")  # a ceiling to cut through
                result = shapes.staircase(g, 7, 1, 7, facing, 4, 3, "oak", support="stone_bricks",
                                          landing_base="oak_planks", railings=True)
                self.assertEqual(len(result["stairs"]), 12)
                self.assertEqual(len(result["landing"]), 6)
                expected = [(7 + dx*i + abs(dz)*j, min(i+2, 5), 7 + dz*i + abs(dx)*j)
                            for i in range(6) for j in (-1, 3)]
                self.assertEqual(result["railings"], expected)
                for x, y, z in expected:
                    self.assertEqual(g.get(x, y, z), "minecraft:oak_fence")
                    self.assertNotEqual(g.get(x, y-1, z), AIR)
                for x, y, z in result["stairs"] + result["landing"]:
                    self.assertEqual(g.get(x, y+1, z), AIR)
                    self.assertEqual(g.get(x, y+2, z), AIR)
                self.assertEqual(audit.stair_audit(g)["problems"], 0)

    def test_railings_clip_to_grid_and_headroom_can_be_preserved(self):
        g = Grid(3, 6, 4)
        g.put(1, 2, 0, "glass")
        result = shapes.staircase(g, 0, 1, 0, "south", 2, 2, "stone", clear_headroom=False,
                                  landing_depth=0, railings=True)
        self.assertEqual(g.get(1, 2, 0), "minecraft:glass")
        self.assertEqual(result["railings"], [(2, 2, 0), (2, 3, 1)])
        self.assertEqual(result["landing"], [])

    def test_full_block_materials_and_overrides(self):
        for base, block in [("oak", "oak_planks"), ("minecraft:dark_oak_stairs", "dark_oak_planks"),
                            ("stone_brick", "stone_bricks"), ("deepslate_tile", "deepslate_tiles"),
                            ("quartz", "quartz_block"), ("smooth_quartz", "smooth_quartz"),
                            ("cobblestone", "cobblestone")]:
            with self.subTest(base=base):
                g = Grid(4, 4, 1)
                result = shapes.staircase(g, 0, 1, 0, "east", 2, 1, base)
                self.assertEqual(result["landing"], [(2, 2, 0), (3, 2, 0)])
                self.assertEqual(g.get(2, 2, 0), "minecraft:" + block)
        for landing, expected in [(None, "stone"), ("birch_planks", "birch_planks")]:
            shapes.staircase(g, 0, 1, 0, "east", 2, 1, "spruce", support="stone", landing_base=landing)
            self.assertEqual(g.get(1, 1, 0), "minecraft:stone")
            self.assertEqual(g.get(2, 2, 0), "minecraft:" + expected)


class EntranceTests(unittest.TestCase):
    def test_outer_hinges_and_paired_states(self):
        for facing, axis, first in [("north", "x", "left"), ("south", "x", "right"),
                                    ("east", "z", "left"), ("west", "z", "right")]:
            with self.subTest(facing=facing):
                g = Grid(4, 4, 4)
                states = shapes.double_door(g, 1, 1, 1, "spruce", facing, open=True, powered=True)
                for i, hinge in enumerate((first, "right" if first == "left" else "left")):
                    x, z = (1+i, 1) if axis == "x" else (1, 1+i)
                    self.assertEqual(states[i], g.get(x, 1, z))
                    for y, half in [(1, "lower"), (2, "upper")]:
                        self.assertEqual(parse_state(g.get(x, y, z)), ("minecraft:spruce_door", dict(
                            facing=facing, hinge=hinge, half=half, open="true", powered="true")))

    def test_centered_portal_defaults_and_explicit_modes(self):
        for axis, facing in [("x", "south"), ("z", "east")]:
            with self.subTest(axis=axis):
                g = Grid(12, 8, 12)
                small = shapes.grand_entrance(g, 6, 1, 3, 2, 3, axis=axis)
                self.assertEqual(small["start"], 5)
                self.assertEqual([parse_state(s)[1]["facing"] for s in small["doors"]], [facing]*2)
                for width in (3, 4, 7):
                    g.fill(0, 11, 1, 6, 0, 11, "stone")
                    wide = shapes.grand_entrance(g, 6 + (width % 2)/2, 1, 3, width, 6, axis=axis, depth=2)
                    self.assertEqual(wide["mode"], "open")
                    self.assertEqual(wide["doors"], [])
                    self.assertTrue(all(g.get(*cell) == AIR for cell in wide["opening"]))
        self.assertEqual(len(shapes.grand_entrance(g, 6, 1, 3, 4, 5, gate="doors")["doors"]), 4)
        shapes.grand_entrance(g, 6, 1, 3, 6, 5, gate="bars")
        self.assertEqual(g.get(5, 1, 3), "minecraft:iron_bars")

    def test_invalid_door_rows_rejected_before_carving(self):
        g = Grid(8, 5, 8)
        g.put(2, 1, 3, "stone")
        with self.assertRaises(ValueError):
            shapes.grand_entrance(g, 4, 1, 2, 2, 3, axis="z", facing="north")
        with self.assertRaises(ValueError):
            shapes.grand_entrance(g, 4.5, 1, 2, 5, 3, axis="z", gate="doors")
        with self.assertRaises(ValueError):
            shapes.double_door(g, 2, 1, 3, "oak", "south", count=5)
        self.assertEqual(g.get(2, 1, 3), "minecraft:stone")

    def test_waterlogging_only_where_supported(self):
        g = Grid(1, 3, 1)
        self.assertNotIn("waterlogged", shapes.door_state("minecraft:oak", "north", waterlogged=True))
        for plant in shapes.TALL_PLANTS:
            shapes.tall_plant(g, 0, 1, 0, plant, waterlogged=True)
            self.assertEqual(g.get(0, 1, 0), f"minecraft:{plant}[half=lower]")
            self.assertEqual(g.get(0, 2, 0), f"minecraft:{plant}[half=upper]")
        self.assertIn("waterlogged=true", shapes.trapdoor_state("oak", waterlogged=True))
        self.assertIn("waterlogged=true", shapes.stair_state("oak", "north", waterlogged=True))
