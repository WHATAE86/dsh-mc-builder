"""Original enterable East-Asian buildings for the meridian library.

Exposes ``buildings()`` with two contrasting voxel structures built on ``Grid``:

* ``buildings.teahouse`` -- a Jiangnan white-wall / black-tile teahouse with a
  winding covered corridor, open courtyard, pond, tea tables and stepped
  horse-head gable walls.
* ``buildings.theatre``  -- a vermilion-and-gold Chinese stage with dougong
  brackets, double upturned eaves, a broad proscenium, gilded backdrop and
  hanging lanterns.

Both are deterministic, use only long-lived vanilla block states suitable for
data versions 4189..5023, keep every voxel face-connected to y=0, and leave a
roomy, unobstructed front approach and interior foot space.
"""
from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SCRIPTS = TOOLS.parent / "skills" / "mc-structure-builder" / "scripts"
for _p in (str(SCRIPTS), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from mcgen import Grid  # noqa: E402

# Stable vanilla block states (all present continuously from 1.16 through 1.21.x).
AIR = "minecraft:air"
STONE = "minecraft:stone_bricks"
QUARTZ = "minecraft:smooth_quartz"
WHITE = "minecraft:white_concrete"
BLACK = "minecraft:black_concrete"
TILE = "minecraft:deepslate_tiles"
OAK = "minecraft:oak_planks"
DARK = "minecraft:dark_oak_planks"
LOG = "minecraft:oak_log"
GLASS = "minecraft:glass"
WATER = "minecraft:water[level=0]"
GRASS = "minecraft:grass_block"
MOSS = "minecraft:moss_block"
LEAVES = "minecraft:cherry_leaves[distance=7,persistent=true,waterlogged=false]"
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
PENDANT = 'minecraft:lantern[hanging=true,waterlogged=false]'
RED = "minecraft:red_concrete"
RED_WOOL = "minecraft:red_wool"
GOLD = "minecraft:gold_block"
YELLOW = "minecraft:yellow_concrete"
GREEN = "minecraft:dark_prismarine"


def _p(g: Grid, x: int, y: int, z: int, state: str) -> None:
    g.put(x, y, z, state, skip_out_of_bounds=True)


def _f(g: Grid, x0: int, x1: int, y0: int, y1: int, z0: int, z1: int,
       state: str) -> None:
    g.fill(x0, x1, y0, y1, z0, z1, state, clip=True)


def _lattice(g: Grid, x0: int, x1: int, y0: int, y1: int, z: int,
             frame: str = DARK, pane: str = GLASS) -> None:
    """A framed wooden lattice casement set into a wall plane at constant z."""
    _f(g, x0, x1, y0, y1, z, z, frame)
    ix0, ix1 = min(x0 + 1, x1), max(x0, x1 - 1)
    iy0, iy1 = min(y0 + 1, y1), max(y0, y1 - 1)
    if ix0 == ix1:
        ix0, ix1 = (x0 + x1) // 2, (x0 + x1) // 2
    if iy0 == iy1:
        iy0, iy1 = (y0 + y1) // 2, (y0 + y1) // 2
    _f(g, ix0, ix1, iy0, iy1, z, z, pane)
    for x in range(x0 + 2, x1 - 1, 2):
        _f(g, x, x, iy0, iy1, z, z, frame)
    for y in range(y0 + 2, y1 - 1, 2):
        _f(g, ix0, ix1, y, y, z, z, frame)


def _lattice_x(g: Grid, x: int, z0: int, z1: int, y0: int, y1: int,
               frame: str = DARK, pane: str = GLASS) -> None:
    """A framed lattice casement set into a wall plane at constant x."""
    _f(g, x, x, y0, y1, z0, z1, frame)
    iz0, iz1 = min(z0 + 1, z1), max(z0, z1 - 1)
    iy0, iy1 = min(y0 + 1, y1), max(y0, y1 - 1)
    if iz0 == iz1:
        iz0, iz1 = (z0 + z1) // 2, (z0 + z1) // 2
    if iy0 == iy1:
        iy0, iy1 = (y0 + y1) // 2, (y0 + y1) // 2
    _f(g, x, x, iy0, iy1, iz0, iz1, pane)
    for z in range(z0 + 2, z1 - 1, 2):
        _f(g, x, x, iy0, iy1, z, z, frame)
    for y in range(y0 + 2, y1 - 1, 2):
        _f(g, x, x, y, y, iz0, iz1, frame)


def _hang_lantern(g: Grid, x: int, y_beam: int, z: int) -> None:
    """Suspend a lantern from a solid beam immediately above it."""
    _p(g, x, y_beam, z, DARK)
    _p(g, x, y_beam - 1, z, PENDANT)


def _tea_table(g: Grid, x: int, z: int) -> None:
    """A low lacquered tea table with a pedestal, tea set and two stools."""
    _p(g, x, 1, z, DARK)
    _f(g, x - 1, x, 2, 2, z, z, OAK)
    _p(g, x, 3, z, WHITE)            # teapot / cup
    _p(g, x - 1, 1, z - 1, DARK)     # stool
    _p(g, x, 1, z + 1, DARK)         # stool


def build_teahouse() -> Grid:
    """21 x 13 x 17 asymmetric Jiangnan teahouse around a planted courtyard."""
    X, Y, Z = 21, 13, 17
    g = Grid(X, Y, Z)

    # ---------------------------------------------------------------- ground
    _f(g, 0, X - 1, 0, 0, 0, Z - 1, STONE)
    _f(g, 0, X - 1, 0, 0, 0, 1, QUARTZ)       # front forecourt
    _f(g, 6, 14, 0, 0, 2, 11, QUARTZ)         # open courtyard paving
    for x in range(1, 20, 3):                 # stone joint rhythm
        _p(g, x, 0, 0, STONE)
    # Raised pool over a continuous stone bed, safe even above air.
    _f(g, 8, 12, 0, 0, 6, 10, STONE)
    _f(g, 9, 11, 1, 1, 7, 9, WATER)
    for x in range(8, 13):
        _p(g, x, 1, 6, MOSS if x % 2 else STONE)
        _p(g, x, 1, 10, STONE)
    for z in range(7, 10):
        _p(g, 8, 1, z, STONE)
        _p(g, 12, 1, z, STONE)
    _p(g, 10, 1, 7, QUARTZ)                   # stepping slab across pond
    _p(g, 10, 1, 9, QUARTZ)

    # ------------------------------------------------- front screen & gate
    _f(g, 0, 7, 1, 1, 1, 1, STONE)
    _f(g, 13, 20, 1, 1, 1, 1, STONE)
    _f(g, 0, 7, 2, 4, 1, 1, WHITE)
    _f(g, 13, 20, 2, 4, 1, 1, WHITE)
    _lattice(g, 1, 4, 2, 3, 1)
    _lattice(g, 16, 19, 2, 3, 1)
    _f(g, 0, 7, 5, 5, 0, 2, TILE)
    _f(g, 13, 20, 5, 5, 0, 2, TILE)
    _f(g, 0, 7, 6, 6, 1, 1, BLACK)
    _f(g, 13, 20, 6, 6, 1, 1, BLACK)
    # Gate piers and miniature tiled gatehouse (5-wide, 4-high clear opening).
    _f(g, 7, 7, 1, 5, 0, 2, DARK)
    _f(g, 13, 13, 1, 5, 0, 2, DARK)
    _f(g, 8, 12, 5, 5, 0, 2, TILE)
    _f(g, 8, 12, 6, 6, 1, 1, BLACK)
    _f(g, 8, 12, 4, 4, 1, 1, DARK)            # lintel over the gateway
    for x, z in ((6, 0), (14, 0), (6, 2), (14, 2)):
        _p(g, x, 6, z, TILE)                  # lightly lifted eave corners
    _p(g, 10, 7, 1, BLACK)                    # gate finial

    # ---------------------------- west two-storey wing with horse-head walls
    # Shell: x=0..4, z=2..16, ground y=1..4, upper y=6..8, floor y=5.
    _f(g, 0, 0, 1, 7, 2, 16, WHITE)
    _f(g, 0, 4, 1, 7, 2, 2, WHITE)
    _f(g, 0, 4, 1, 7, 16, 16, WHITE)
    _f(g, 4, 4, 1, 7, 2, 16, WHITE)
    _f(g, 1, 5, 5, 5, 3, 15, DARK)            # upper floor + balcony deck
    for z in (2, 5, 8, 11, 14, 16):
        _f(g, 4, 4, 1, 3, z, z, DARK)          # timber posts along courtyard
    for a, b in ((3, 4), (6, 7), (9, 10), (12, 13)):
        _f(g, 4, 4, 1, 3, a, b, AIR)           # arcade openings to corridor
        _f(g, 4, 4, 4, 4, a, b, DARK)          # lintel
    _lattice_x(g, 0, 4, 6, 2, 3)
    _lattice_x(g, 0, 10, 12, 2, 3)
    _lattice_x(g, 0, 4, 6, 6, 7)
    _lattice_x(g, 0, 10, 12, 6, 7)
    _lattice(g, 1, 3, 6, 7, 2)
    _lattice(g, 1, 3, 6, 7, 16)
    # Balcony rail facing the courtyard.
    for z in range(3, 16):
        if z % 3 == 0:
            _p(g, 5, 6, z, DARK)
        elif z != 4:
            _p(g, 5, 6, z, DARK)
    _f(g, 5, 5, 6, 6, 3, 15, DARK)
    # Dark tile gable roof running along z, ridge at x=2 (solid stacked courses).
    _f(g, 0, 4, 8, 8, 1, 16, TILE)
    _f(g, 1, 3, 9, 9, 1, 16, TILE)
    _f(g, 2, 2, 10, 10, 1, 16, TILE)
    _f(g, 2, 2, 11, 11, 1, 16, BLACK)         # ridge cap
    # Stepped horse-head walls at both gable ends.
    for z in (2, 16):
        steps = ((0, 9), (1, 10), (2, 11), (3, 10), (4, 9))
        for x, top in steps:
            _f(g, x, x, 8, top, z, z, WHITE)
            _p(g, x, top + 1, z, BLACK)
    # Upturned corner tips on the west wing eaves.
    for z in (1, 16):
        _p(g, 0, 9, z, BLACK)
        _p(g, 4, 9, z, BLACK)

    # --------------------------------------- west & east covered corridors
    _f(g, 5, 6, 5, 5, 2, 13, TILE)
    _f(g, 14, 15, 5, 5, 2, 13, TILE)
    _f(g, 5, 5, 6, 6, 2, 13, TILE)
    _f(g, 15, 15, 6, 6, 2, 13, TILE)
    for z in (2, 5, 8, 11, 13):
        _f(g, 6, 6, 1, 4, z, z, DARK)
        _f(g, 14, 14, 1, 4, z, z, DARK)
    _f(g, 6, 6, 4, 4, 2, 13, DARK)
    _f(g, 14, 14, 4, 4, 2, 13, DARK)
    for z in (4, 7, 10):
        _hang_lantern(g, 6, 4, z)
        _hang_lantern(g, 14, 4, z)

    # --------------------------- east single-storey tea room (lower silhouette)
    _f(g, 20, 20, 1, 4, 2, 16, WHITE)
    _f(g, 16, 20, 1, 4, 2, 2, WHITE)
    _f(g, 16, 20, 1, 4, 16, 16, WHITE)
    _f(g, 16, 16, 4, 4, 2, 16, DARK)
    for z in (2, 5, 8, 11, 14, 16):
        _f(g, 16, 16, 1, 3, z, z, DARK)        # timber posts
    _lattice_x(g, 20, 4, 6, 2, 3)
    _lattice_x(g, 20, 10, 12, 2, 3)
    _lattice(g, 17, 19, 2, 3, 2)
    _lattice(g, 17, 19, 2, 3, 16)
    _f(g, 16, 20, 5, 5, 1, 16, TILE)
    _f(g, 17, 19, 6, 6, 1, 16, TILE)
    _f(g, 18, 18, 7, 7, 1, 16, TILE)
    _f(g, 18, 18, 8, 8, 1, 16, BLACK)
    for z in (1, 16):
        _p(g, 16, 6, z, BLACK)
        _p(g, 20, 6, z, BLACK)

    # ----------------------------------------- rear main tea hall (正厅)
    _f(g, 7, 7, 1, 5, 12, 16, WHITE)
    _f(g, 13, 13, 1, 5, 12, 16, WHITE)
    _f(g, 7, 13, 1, 5, 16, 16, WHITE)
    _f(g, 7, 8, 1, 5, 12, 12, WHITE)
    _f(g, 12, 13, 1, 5, 12, 12, WHITE)
    _f(g, 9, 11, 5, 5, 12, 12, DARK)          # open 3-wide hall entrance
    _lattice(g, 9, 11, 3, 4, 16)
    _lattice_x(g, 7, 13, 14, 2, 3)
    _lattice_x(g, 13, 13, 14, 2, 3)
    # Tiled hipped roof with gently lifted corners (solid stacked courses).
    _f(g, 6, 14, 6, 6, 11, 16, TILE)
    _f(g, 7, 13, 7, 7, 12, 16, TILE)
    _f(g, 8, 12, 8, 8, 13, 15, TILE)
    _f(g, 9, 11, 8, 8, 13, 14, BLACK)
    for x, z in ((6, 11), (14, 11), (6, 16), (14, 16)):
        _p(g, x, 7, z, BLACK)
    # Tea counter & shelving inside the rear hall.
    _f(g, 8, 12, 1, 1, 15, 15, DARK)
    _f(g, 8, 12, 2, 2, 16, 16, OAK)
    _p(g, 9, 3, 16, WHITE)
    _p(g, 11, 3, 16, WHITE)
    _tea_table(g, 8, 14)
    _tea_table(g, 12, 14)
    _hang_lantern(g, 10, 5, 13)

    # -------------------------------------------- courtyard furnishings
    _tea_table(g, 7, 5)
    _tea_table(g, 13, 8)
    _tea_table(g, 17, 5)
    _tea_table(g, 17, 10)
    _tea_table(g, 2, 8)
    # Dwarf flowering tree in a mossy stone planter.
    _f(g, 7, 9, 1, 1, 3, 5, MOSS)
    _f(g, 8, 8, 2, 4, 4, 4, LOG)
    for x, y, z in ((8, 5, 4), (7, 5, 4), (9, 5, 4), (8, 5, 3), (8, 5, 5),
                    (8, 6, 4), (7, 6, 4), (9, 6, 4), (8, 6, 3), (8, 6, 5), (8, 7, 4)):
        _p(g, x, y, z, LEAVES)
    _p(g, 8, 4, 4, LOG)
    # Forecourt stone lanterns flanking the gate.
    for x in (4, 16):
        _f(g, x, x, 1, 2, 0, 0, STONE)
        _p(g, x, 3, 0, LANTERN)
        _p(g, x, 4, 0, TILE)
    for x in (1,2,18,19):
        _p(g,x,1,0,'moss_block');_p(g,x,2,0,'azure_bluet' if x%2 else 'allium')
    for x in (7,13):
        _p(g,x,4,0,'dark_oak_planks'); _p(g,x,3,0,PENDANT)
    for z in (3,7,11,15):
        _p(g,20,1,z,'chiseled_stone_bricks')
        _f(g,20,20,2,4,z,z,'stripped_dark_oak_log[axis=y]')
    for x in (0,5,15,20):
        for z in range(2,17,2):
            if g.get(x,5,z)==TILE:_p(g,x,5,z,'deepslate_bricks')
    return g


def _lower_roof_height(x: int, z: int) -> int:
    """Hipped double-eave roof height field for the theatre's lower tier."""
    dx = max(0, 6 - x, x - 16)
    dz = max(0, 8 - z, z - 14)
    return 11 - min(max(dx, dz), 2)


def _upper_roof_height(x: int, z: int) -> int:
    dx = max(0, 9 - x, x - 13)
    dz = max(0, 9 - z, z - 13)
    return 17 - min(max(dx, dz), 2)


def build_theatre() -> Grid:
    """23 x 19 x 19 vermilion-and-gold Chinese opera stage with double eaves."""
    X, Y, Z = 23, 19, 19
    g = Grid(X, Y, Z)

    # ---------------------------------------------------------------- ground
    _f(g, 0, X - 1, 0, 0, 0, Z - 1, STONE)
    _f(g, 0, X - 1, 0, 0, 0, 4, QUARTZ)       # audience forecourt
    for x in range(0, X, 2):
        _p(g, x, 0, 0, STONE)                 # forecourt border
    _f(g, 6, 16, 0, 0, 5, 14, DARK)           # stage boards
    _f(g, 6, 16, 0, 0, 5, 5, GOLD)            # gilded stage front edge
    _f(g, 6, 6, 0, 0, 5, 14, GOLD)
    _f(g, 16, 16, 0, 0, 5, 14, GOLD)
    _f(g, 10, 12, 0, 0, 6, 14, RED_WOOL)      # ceremonial carpet runner

    # ------------------------------------------ proscenium (台口) & wings
    for x0 in (5, 16):
        _f(g, x0, x0 + 1, 1, 8, 5, 6, RED)
    for y in (1, 5, 8):
        for x0 in (5, 16):
            _f(g, x0, x0 + 1, y, y, 5, 6, GOLD)   # column collars
    _f(g, 7, 15, 7, 7, 5, 6, RED)
    _f(g, 7, 15, 8, 8, 5, 6, GOLD)
    _f(g, 9, 13, 6, 6, 5, 5, YELLOW)          # painted proscenium plaque
    # Flanking front wings with patterned casements and side backstage portals.
    for a, b in ((0, 4), (18, 22)):
        _f(g, a, b, 1, 8, 5, 5, RED)
        _f(g, a, b, 1, 1, 5, 5, GOLD)
        _f(g, a, b, 8, 8, 5, 5, GOLD)
    _f(g, 1, 2, 1, 3, 5, 5, DARK)             # 出将 / 入相 side portals
    _f(g, 20, 21, 1, 3, 5, 5, DARK)
    _f(g, 1, 2, 4, 4, 5, 5, GOLD)
    _f(g, 20, 21, 4, 4, 5, 5, GOLD)
    _lattice(g, 0, 0, 4, 6, 5, frame=GOLD, pane=YELLOW)
    _lattice(g, 3, 4, 4, 6, 5, frame=GOLD, pane=YELLOW)
    _lattice(g, 18, 19, 4, 6, 5, frame=GOLD, pane=YELLOW)
    _lattice(g, 22, 22, 4, 6, 5, frame=GOLD, pane=YELLOW)

    # --------------------------------------------- side & rear enclosing walls
    _f(g, 0, 0, 1, 8, 6, 18, RED)
    _f(g, 22, 22, 1, 8, 6, 18, RED)
    _f(g, 0, 22, 1, 8, 18, 18, RED)
    _f(g, 5, 5, 1, 8, 7, 18, RED)
    _f(g, 17, 17, 1, 8, 7, 18, RED)
    for z in (7, 8, 15, 16):
        _f(g, 5, 5, 1, 3, z, z, DARK)         # backstage connections
        _f(g, 17, 17, 1, 3, z, z, DARK)
    for y in (1, 4, 8):
        _f(g, 0, 0, y, y, 6, 18, GOLD)
        _f(g, 22, 22, y, y, 6, 18, GOLD)
        _f(g, 0, 22, y, y, 18, 18, GOLD)
    for z in (8, 12, 16):
        _lattice_x(g, 0, z, z + 1, 5, 7, frame=GOLD, pane=YELLOW)
        _lattice_x(g, 22, z, z + 1, 5, 7, frame=GOLD, pane=YELLOW)

    # ------------------------------------------- gilded backdrop screen
    _f(g, 6, 16, 1, 9, 15, 15, DARK)
    _f(g, 7, 15, 2, 8, 15, 15, RED)
    _f(g, 7, 15, 2, 2, 15, 15, GOLD)
    _f(g, 7, 15, 8, 8, 15, 15, GOLD)
    _f(g, 7, 7, 2, 8, 15, 15, GOLD)
    _f(g, 15, 15, 2, 8, 15, 15, GOLD)
    # Radiant sun / cloud medallion in gold.
    for x, y in ((11, 6), (10, 5), (12, 5), (10, 7), (12, 7), (11, 4),
                 (11, 8), (9, 6), (13, 6), (8, 4), (14, 4), (8, 7), (14, 7)):
        _p(g, x, y, 15, GOLD)
    _p(g, 11, 6, 14, YELLOW)                 # raised central boss
    _f(g, 7, 8, 1, 3, 15, 15, DARK)          # side portal frames
    _f(g, 14, 15, 1, 3, 15, 15, DARK)
    for x in (7, 14):
        _f(g, x, x + 1, 4, 4, 15, 15, GOLD)

    # -------------------------------------- dougong bracket sets (斗拱)
    for x in (5, 7, 9, 11, 13, 15, 17):
        _p(g, x, 7, 4, RED)                  # lower arm supported by lintel
        _p(g, x, 8, 4, GOLD)                 # projecting gold bracket
        _p(g, x, 8, 5, GOLD)                 # tie back to proscenium
        _p(g, x, 9, 4, GREEN)                # seat under first eave
    for x in (0, 3, 19, 22):
        _p(g, x, 8, 4, GOLD)
        _p(g, x, 9, 4, GREEN)

    # ------------------------------------------ first (lower) sweeping eave
    for x in range(0, X):
        for z in range(3, 18):
            for y in range(9, _lower_roof_height(x, z) + 1):
                _p(g, x, y, z, GREEN)
    _f(g, 6, 16, 11, 11, 8, 14, GREEN)       # glazed green tile plateau
    _f(g, 11, 11, 11, 11, 8, 14, GOLD)       # gilded central ridge
    _f(g, 6, 16, 11, 11, 11, 11, GOLD)
    for x in range(0, X):
        _p(g, x, 9, 3, GREEN)
        _p(g, x, 9, 17, GREEN)
    for z in range(3, 18):
        _p(g, 0, 9, z, GREEN)
        _p(g, 22, 9, z, GREEN)
    # Upturned flying corners (翘角) on the lower eave.
    for cx, sx in ((0, 1), (22, -1)):
        for cz, sz in ((3, 1), (17, -1)):
            _p(g, cx, 10, cz, GREEN)
            for d in range(1, 3):
                _p(g, cx + sx * d, 10, cz, GOLD if d == 2 else GREEN)
                _p(g, cx, 10, cz + sz * d, GOLD if d == 2 else GREEN)
            _p(g, cx, 11, cz, GOLD)

    # ------------------------------------ upper tier: colonnade & clerestory
    for x in (6, 11, 16):
        for z in (7, 11, 15):
            _f(g, x, x, 10, 12, z, z, RED)
            _p(g, x, 12, z, GOLD)
    _f(g, 5, 17, 12, 12, 6, 16, RED)         # upper gallery deck
    for x in range(5, 18):
        _p(g, x, 12, 6, GOLD)
        _p(g, x, 12, 16, GOLD)
    for z in range(6, 17):
        _p(g, 5, 12, z, GOLD)
        _p(g, 17, 12, z, GOLD)
    _f(g, 6, 16, 13, 14, 6, 6, RED)          # upper front clerestory
    _f(g, 6, 16, 13, 14, 16, 16, RED)
    _f(g, 5, 5, 13, 14, 7, 15, RED)
    _f(g, 17, 17, 13, 14, 7, 15, RED)
    _lattice(g, 8, 14, 13, 14, 6, frame=GOLD, pane=YELLOW)
    _lattice(g, 8, 14, 13, 14, 16, frame=GOLD, pane=YELLOW)
    for x in (6, 8, 10, 12, 14, 16):
        _p(g, x, 15, 5, GOLD)                # upper dougong row
        _p(g, x, 15, 6, GOLD)
        _p(g, x, 14, 5, RED)

    # ------------------------------------------- second (upper) upturned eave
    for x in range(4, 19):
        for z in range(5, 18):
            for y in range(15, _upper_roof_height(x, z) + 1):
                _p(g, x, y, z, GREEN)
    _f(g, 9, 13, 17, 17, 9, 13, GREEN)
    _f(g, 11, 11, 17, 17, 9, 13, GOLD)
    _f(g, 9, 13, 17, 17, 11, 11, GOLD)
    for x in range(4, 19):
        _p(g, x, 15, 5, GREEN)
        _p(g, x, 15, 17, GREEN)
    for z in range(5, 18):
        _p(g, 4, 15, z, GREEN)
        _p(g, 18, 15, z, GREEN)
    for cx, sx in ((4, 1), (18, -1)):
        for cz, sz in ((5, 1), (17, -1)):
            _p(g, cx, 16, cz, GREEN)
            for d in range(1, 3):
                _p(g, cx + sx * d, 16, cz, GOLD if d == 2 else GREEN)
                _p(g, cx, 16, cz + sz * d, GOLD if d == 2 else GREEN)
            _p(g, cx, 17, cz, GOLD)
    _f(g, 11, 11, 18, 18, 11, 11, GOLD)      # crowning finial

    # ---------------------------------------------- lanterns & stage props
    for x in (4, 8, 12, 16, 20):
        _p(g, x, 8, 3, RED)
        _p(g, x, 7, 3, PENDANT)
    for x in (4, 18):
        _f(g, x, x, 1, 6, 1, 1, RED)         # forecourt lantern post
        _p(g, x, 7, 1, GOLD)
        _p(g, x + (1 if x == 4 else -1), 6, 1, GOLD)
        _p(g, x + (1 if x == 4 else -1), 5, 1, PENDANT)
    # Painted banner standards framing the stage.
    for x in (8, 14):
        _f(g, x, x, 1, 6, 9, 9, DARK)
        _f(g, x, x, 2, 5, 8, 8, RED_WOOL)
        _p(g, x, 7, 9, GOLD)
    # Two stage side tables with gilded tea service.
    for x in (8, 14):
        _p(g, x, 1, 12, DARK)
        _p(g, x, 2, 12, OAK)
        _p(g, x, 3, 12, GOLD)
    for x in range(23):
        _p(g,x,0,0,'polished_andesite' if x not in (10,11,12) else RED_WOOL)
        if x%2==0 and g.get(x,9,3)==GREEN:
            _p(g,x,9,3,'oxidized_cut_copper')
    for x in (1,2,20,21):
        _f(g,x,x,1,3,5,5,AIR)
    for x in (4,18):
        _p(g,x,1,1,'chiseled_stone_bricks')
        _p(g,x,5,1,'mangrove_planks')
    for x in (6,16):
        _p(g,x,1,5,'chiseled_quartz_block')
        _p(g,x,4,5,'mangrove_planks')
    for x in range(9,14):_p(g,x,6,5,'dark_oak_planks' if x!=11 else GOLD)
    return g


def buildings() -> list[dict]:
    """Return the two original eastern buildings as library-ready records."""
    return [
        {
            "id": "buildings.teahouse",
            "name": "白墙黛瓦听雨茶舍",
            "description": (
                "江南园林式茶舍：粉墙黛瓦与层叠马头墙围出一方天井，"
                "回廊绕庭，曲水石池、矮樱、茶案与檐下灯笼相映，"
                "前设开放门厅与茶点正厅，可沿石径入内小坐。"
            ),
            "tags": ["江南", "白墙黛瓦", "马头墙", "回廊", "庭院", "茶舍"],
            "grid": build_teahouse(),
            "entry": (10, 1, 0),
            "target": (10, 1, 13),
        },
        {
            "id": "buildings.theatre",
            "name": "朱红金饰重檐戏台",
            "description": (
                "传统中式戏台：朱漆立柱托起斗拱与绿琉璃重檐翘角，"
                "台口宽阔，台心铺红毯，后方设金饰日轮彩屏与出将入相侧门，"
                "檐下悬挂朱红灯笼，台前留有观戏广场，可直接步上戏台。"
            ),
            "tags": ["戏台", "朱红金饰", "斗拱", "重檐翘角", "台口", "灯笼"],
            "grid": build_theatre(),
            "entry": (11, 1, 0),
            "target": (11, 1, 10),
        },
    ]
