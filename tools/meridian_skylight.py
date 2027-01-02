"""Original skylight buildings for the meridian library.

Two compact, richly detailed and strongly contrasted enterable structures:
  1. buildings.conservatory  - Victorian verdigris crystal palm house
  2. buildings.observatory   - Split-level blue-domed astronomical observatory

Both use only block states available across DataVersion 4189..5023, sit on a
continuous y=0 plinth, keep <=4096 occupied cells and <=64 palette states
(including air), and expose an open front (-Z) entrance with clear headroom.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "mc-structure-builder" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from mcgen import Grid, shapes  # noqa: E402


def _put(g, x, y, z, state):
    if 0 <= x < g.X and 0 <= y < g.Y and 0 <= z < g.Z:
        g.put(x, y, z, state)


def _clear(g, x0, x1, y0, y1, z0, z1):
    g.clear(max(0, x0), min(g.X - 1, x1), max(0, y0), min(g.Y - 1, y1),
            max(0, z0), min(g.Z - 1, z1))


def _hanging_lamp(g, x, roof_y, z, drop, chain="dark_oak_fence"):
    """Hang a lantern from an overhead beam; chain touches the beam and lamp."""
    for y in range(roof_y - 1, roof_y - 1 - drop, -1):
        _put(g, x, y, z, chain)
    _put(g, x, roof_y - 1 - drop, z,
         "lantern[hanging=true,waterlogged=false]")


# ---------------------------------------------------------------------------
# 1. Victorian crystal conservatory (23 x 17 x 19)
# ---------------------------------------------------------------------------
def _conservatory():
    X, Y, Z = 23, 17, 19
    g = Grid(X, Y, Z)

    CU = "oxidized_copper"
    EX = "exposed_copper"
    GD = "gold_block"
    GL = "glass"
    SB = "stone_bricks"
    QT = "smooth_quartz"
    CL = "calcite"
    DW = "dark_oak_planks"
    MOSS = "moss_block"
    LOG = "oak_log[axis=y]"
    LEAF = "oak_leaves[persistent=true,distance=1,waterlogged=false]"
    WATER = "water[level=0]"
    SEA = "sea_lantern"
    FLOWERS = ("poppy", "oxeye_daisy", "cornflower", "lily_of_the_valley")

    bays = (2, 5, 8, 11, 14, 17)
    cx = 11

    # ---- y=0 continuous plinth & patterned promenade ---------------------
    g.fill(0, X - 1, 0, 0, 0, Z - 1, SB)
    for x in range(X):
        _put(g, x, 0, 0, CL)
        _put(g, x, 0, Z - 1, CL)
    for z in range(Z):
        _put(g, 0, 0, z, CL)
        _put(g, X - 1, 0, z, CL)
    g.fill(10, 12, 0, 0, 0, 17, QT)          # central axial promenade
    g.fill(2, 20, 0, 0, 9, 9, QT)            # transverse garden walk
    for x in (3, 19):
        for z in (5, 13):
            g.fill(x - 1, x + 1, 0, 0, z - 1, z + 1, MOSS)

    # ---- outer wing walls: copper plinth, glass curtains, copper mullions -
    for wx in (1, 21):
        for z in range(2, 18):
            _put(g, wx, 1, z, CU)
            for y in range(2, 7):
                _put(g, wx, y, z, CU if z in bays else GL)
            _put(g, wx, 7, z, CU)
        # decorative verdigris pilaster caps / gold rosettes
        for z in bays:
            _put(g, wx, 8, z, GD)

    for wz in (2, 17):
        for wx0, wx1 in ((1, 6), (16, 21)):
            for x in range(wx0, wx1 + 1):
                mullion = x in (wx0, wx0 + 3, wx1)
                _put(g, x, 1, wz, CU)
                for y in range(2, 7):
                    _put(g, x, y, wz, CU if mullion else GL)
                _put(g, x, 7, wz, CU)
            # arched fanlight crest in each wing end
            _put(g, wx0 + 1, 8, wz, CU)
            _put(g, wx0 + 2, 9, wz, CU)
            _put(g, wx0 + 2, 8, wz, GL)
            _put(g, wx1 - 1, 8, wz, CU)
            _put(g, wx1 - 2, 9, wz, CU)
            _put(g, wx1 - 2, 8, wz, GL)

    # ---- central nave side arcade + clerestory ---------------------------
    for sx in (6, 16):
        for z in range(2, 18):
            if z in bays:
                for y in range(1, 11):
                    _put(g, sx, y, z, CU)
                _put(g, sx, 11, z, EX)
            else:
                for y in range(8, 11):
                    _put(g, sx, y, z, GL)
                _put(g, sx, 7, z, CU)         # arcade transom

    # ---- front (-Z) and back (+Z) nave walls ----------------------------
    for wz in (2, 17):
        for x in range(7, 16):
            for y in range(1, 10):
                mullion = x in (7, 9, 13, 15)
                _put(g, x, y, wz, CU if mullion else GL)
        _put(g, cx, 1, wz, CU)
        _put(g, cx, 10, wz, CU)
        for x in (10, 12):
            _put(g, x, 8, wz, GD)
        # rose / sunburst tracery above the tall central lights
        for dx, dy in ((-2, 2), (-1, 3), (0, 4), (1, 3), (2, 2)):
            _put(g, cx + dx, 5 + dy, wz, EX)
        _put(g, cx, 9, wz, GD)

    # Grand arched front doorway (5 wide, 7 tall, completely open)
    _clear(g, 9, 13, 1, 5, 2, 2)
    _clear(g, 10, 12, 6, 6, 2, 2)
    _clear(g, 11, 11, 7, 8, 2, 2)
    for y in range(1, 7):
        _put(g, 8, y, 2, CU)
        _put(g, 14, y, 2, CU)
    for x, y in ((9, 6), (10, 7), (11, 8), (12, 7), (13, 6), (11, 9)):
        _put(g, x, y, 2, EX)
    _put(g, 8, 7, 2, GD)
    _put(g, 14, 7, 2, GD)

    # ---- portico vestibule protruding to z=0 ----------------------------
    for px in (8, 14):
        for pz in (0, 1):
            for y in range(1, 7):
                _put(g, px, y, pz, CU)
            _put(g, px, 7, pz, GD)
    for x in range(8, 15):
        _put(g, x, 7, 0, CU)
        _put(g, x, 8, 0, GL)
        _put(g, x, 7, 1, CU)
    for x in (9, 10, 12, 13):
        _put(g, x, 9, 0, EX)
    _put(g, 11, 9, 0, GD)
    _put(g, 11, 10, 0, GD)
    _clear(g, 9, 13, 1, 6, 0, 1)              # open portico approach
    _clear(g, 11, 11, 7, 8, 0, 1)

    # ---- lean-to wing roofs (stepped glass + verdigris ribs) -------------
    wing_y = {1: 6, 2: 7, 3: 7, 4: 8, 5: 8, 6: 9,
              16: 9, 17: 8, 18: 8, 19: 7, 20: 7, 21: 6}
    for z in range(2, 18):
        rib = z in bays
        for x, y in wing_y.items():
            _put(g, x, y, z, CU if rib else GL)
        # vertical step risers keep the glazed slope 6-face connected
        for x in range(1, 6):
            if wing_y[x + 1] > wing_y[x]:
                _put(g, x + 1, wing_y[x], z, CU if rib else GL)
        for x in range(16, 21):
            if wing_y[x] > wing_y[x + 1]:
                _put(g, x, wing_y[x + 1], z, CU if rib else GL)
    # copper gutters along outer eaves and ridge purlins
    for z in range(2, 18):
        _put(g, 1, 6, z, CU)
        _put(g, 21, 6, z, CU)

    # ---- central barrel vault (x=6..16, y=10..14) ------------------------
    vault_h = {6: 10, 7: 11, 8: 12, 9: 13, 10: 14, 11: 14, 12: 14,
               13: 13, 14: 12, 15: 11, 16: 10}
    for z in range(2, 18):
        rib = z in bays
        for x, y in vault_h.items():
            _put(g, x, y, z, CU if rib else GL)
        # riser cells make every diagonal vault step 6-face connected
        for x in range(6, 16):
            a, b = vault_h[x], vault_h[x + 1]
            if b > a:
                _put(g, x + 1, a, z, CU if rib else GL)
            elif a > b:
                _put(g, x, b, z, CU if rib else GL)
    # end gables under the barrel vault
    for wz in (2, 17):
        for x in range(6, 17):
            for y in range(10, vault_h[x]):
                _put(g, x, y, wz, CU if x in (6, 9, 13, 16) else GL)
        _clear(g, 9, 13, 10, 12, wz, wz)       # fanlight opening in gable
        for x in range(9, 14):
            _put(g, x, 10, wz, EX)
        _put(g, 11, 11, wz, GD)
    # ridge cresting + cupola lantern + gold finials
    for z in range(2, 18):
        for x in (10, 11, 12):
            _put(g, x, 15, z, CU)
    for z in bays:
        _put(g, 11, 16, z, GD)
    for x in (10, 12):
        for z in (9, 10):
            _put(g, x, 16, z, CU)

    # ---- interior botanical beds, palms and flowers ----------------------
    for bx, bz in ((3, 5), (3, 13), (19, 5), (19, 13)):
        for x in range(bx - 1, bx + 2):
            for z in range(bz - 1, bz + 2):
                rim = x in (bx - 1, bx + 1) or z in (bz - 1, bz + 1)
                _put(g, x, 1, z, CU if rim else MOSS)
        # tall palm / tree in the centre of the bed
        _put(g, bx, 2, bz, LOG)
        _put(g, bx, 3, bz, LOG)
        _put(g, bx, 4, bz, LOG)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if abs(dx) + abs(dz) <= 1:
                    _put(g, bx + dx, 5, bz + dz, LEAF)
        for dx, dz in ((-1, -1), (1, 1)):
            _put(g, bx + dx, 5, bz + dz, LEAF)
        _put(g, bx, 6, bz, LEAF)
        for i, (dx, dz) in enumerate(((-1, 0), (1, 0), (0, -1), (0, 1))):
            _put(g, bx + dx, 1, bz + dz, 'grass_block')
            _put(g, bx + dx, 2, bz + dz, FLOWERS[i])

    # lily basin in the west wing, fully contained by a copper curb
    for x in range(2, 6):
        for z in range(9, 13):
            rim = x in (2, 5) or z in (9, 12)
            _put(g, x, 1, z, CU if rim else WATER)
    _put(g, 3, 0, 10, SEA)
    _put(g, 4, 0, 11, SEA)

    # ---- elevated viewing gallery across the back of the nave ------------
    g.fill(7, 15, 4, 4, 14, 16, DW)
    for x in (7, 11, 15):
        for y in range(1, 4):
            _put(g, x, y, 14, CU)
    _put(g, 7, 4, 14, CU)
    _put(g, 15, 4, 14, CU)
    for x in range(7, 16):
        if not 10 <= x <= 12:
            _put(g, x, 5, 14, 'dark_oak_fence[east=true,north=false,south=false,west=true]')
        _put(g, x, 5, 16, CU)
    shapes.staircase(g, 10, 1, 10, "south", steps=4, width=3,
                     base="dark_oak", support="oxidized_copper",
                     landing_depth=1, landing_base="dark_oak_planks",
                     clear_headroom=True, railings=False)

    # ---- hanging lanterns attached to roof ribs --------------------------
    _hanging_lamp(g, 11, 15, 5, 4)
    _hanging_lamp(g, 11, 15, 11, 4)
    _hanging_lamp(g, 3, 8, 8, 2)
    _hanging_lamp(g, 19, 8, 8, 2)

    # Fluted columns and twin hanging baskets beside the three-wide walk.
    for x in (8,14):
        for y,state in ((1,QT),(2,'chiseled_quartz_block'),(6,EX),(7,GD)):
            _put(g,x,y,0,state)
    for x in (2,4,18,20):
        _put(g,x,1,0,'moss_block')
        _put(g,x,2,0,'pink_tulip' if x in (2,20) else 'cornflower')
    for x in (9,13):
        _put(g,x,6,0,'lantern[hanging=true,waterlogged=false]')

    return g


# ---------------------------------------------------------------------------
# 2. Split-level blue-domed astronomical observatory (21 x 19 x 19)
# ---------------------------------------------------------------------------
def _observatory():
    X, Y, Z = 21, 19, 19
    g = Grid(X, Y, Z)
    cx, cz = 10, 10

    CAL = "calcite"
    DSB = "deepslate_bricks"
    PA = "polished_andesite"
    GD = "gold_block"
    BC = "blue_concrete"
    LBC = "light_blue_concrete"
    LAB = "lapis_block"
    GL = "glass"
    SB = "stone_bricks"
    QT = "smooth_quartz"
    DW = "dark_oak_planks"
    IRON = "light_gray_concrete"
    DIAM = "diamond_block"
    SEA = "sea_lantern"
    BARS = "iron_bars[north=false,east=false,south=false,west=false]"
    PBA = "polished_blackstone"

    # ---- y=0 continuous stepped terrace with star compass inlay ----------
    g.fill(0, X - 1, 0, 0, 0, Z - 1, SB)
    for x in range(X):
        _put(g, x, 0, 0, PA)
        _put(g, x, 0, Z - 1, PA)
    for z in range(Z):
        _put(g, 0, 0, z, PA)
        _put(g, X - 1, 0, z, PA)
    for dx in range(-9, 10):
        for dz in range(-9, 10):
            d2 = dx * dx + dz * dz
            if d2 <= 81:
                if d2 <= 49:
                    _put(g, cx + dx, 0, cz + dz, CAL)
                if 61 <= d2 <= 72:
                    _put(g, cx + dx, 0, cz + dz, LAB)
    for d in range(-7, 8):
        _put(g, cx + d, 0, cz, GD)
        _put(g, cx, 0, cz + d, GD)
    _put(g, cx, 0, cz, LAB)
    g.fill(9, 11, 0, 0, 0, 7, QT)             # ceremonial entry walk

    # ---- circular rotunda wall (r=8, y=1..8) ----------------------------
    for dx in range(-9, 10):
        for dz in range(-9, 10):
            d = math.hypot(dx, dz)
            if 7.35 <= d <= 8.55:
                x, z = cx + dx, cz + dz
                ang = (math.degrees(math.atan2(dz, dx)) + 360) % 360
                pilaster = min(abs(ang - k * 45) for k in range(8)) < 5.5
                for y in range(1, 9):
                    if y == 1:
                        st = DSB
                    elif y == 8:
                        st = GD if pilaster else "oxidized_copper"
                    elif pilaster:
                        st = CAL
                    elif y in (2, 7):
                        st = LAB
                    elif y == 5:
                        st = GD
                    else:
                        st = GL
                    _put(g, x, y, z, st)
                if pilaster:
                    _put(g, x, 9, z, LAB)

    # ---- front portico and grand arched entrance -------------------------
    for px in (7, 13):
        for pz in (1, 2):
            for y in range(1, 7):
                _put(g, px, y, pz, CAL)
            _put(g, px, 7, pz, GD)
    for x in range(7, 14):
        _put(g, x, 7, 0, DSB)
        _put(g, x, 8, 0, BC)
        _put(g, x, 9, 0, GD)
    _put(g, 10, 10, 0, GD)
    for x in (8, 9, 11, 12):
        _put(g, x, 8, 1, GD)
    _put(g, 10, 9, 1, GD)
    # carve open arch through rotunda front wall (z=1..3)
    _clear(g, 8, 12, 1, 5, 1, 3)
    _clear(g, 9, 11, 6, 6, 1, 3)
    _clear(g, 10, 10, 7, 7, 1, 3)
    for x, y in ((8, 6), (9, 7), (10, 8), (11, 7), (12, 6)):
        _put(g, x, y, 2, GD)

    # ---- central raised observing dais (top at y=2, foot level y=3) ------
    for dx in range(-4, 5):
        for dz in range(-4, 5):
            d = math.hypot(dx, dz)
            if d <= 3.45:
                _put(g, cx + dx, 1, cz + dz, DSB)
                _put(g, cx + dx, 2, cz + dz,
                     LAB if abs(dx) == abs(dz) and dx != 0 else CAL)
    for dx, dz in ((-3, 0), (3, 0), (0, -3), (0, 3)):
        _put(g, cx + dx, 2, cz + dz, GD)
    # two face-connected steps from ground aisle onto the dais
    shapes.staircase(g,9,1,5,'south',steps=2,width=3,base='smooth_quartz',
                     landing_depth=1,landing_base=QT,support=DSB)

    # ---- stepped blue dome (y=9..17) with gold star rings ----------------
    radii = {9: 8.5, 10: 7.6, 11: 6.9, 12: 6.1, 13: 5.3,
             14: 4.4, 15: 3.5, 16: 2.4, 17: 1.3}
    inner = {9: 6.8, 10: 5.9, 11: 5.2, 12: 4.4, 13: 3.6,
             14: 2.7, 15: 1.8, 16: 0.9, 17: -1.0}
    for y, r in radii.items():
        for dx in range(-9, 10):
            for dz in range(-9, 10):
                d = math.hypot(dx, dz)
                shell = inner[y] < d <= r
                if not shell:
                    continue
                x, z = cx + dx, cz + dz
                ang = (math.degrees(math.atan2(dz, dx)) + 360) % 360
                meridian = min(abs(ang - k * 45) for k in range(8)) < 6.0
                if y in (11, 14):
                    st = GD if (dx + dz + y) % 4 == 0 else LAB
                elif meridian or (y == 17):
                    st = LAB
                elif (dx + dz + y) % 9 == 0:
                    st = GD                     # golden stars on the dome
                elif (dx - dz + y) % 4 == 0:
                    st = LBC
                else:
                    st = BC
                _put(g, x, y, z, st)

    # wide telescope slit through the eastern dome sector, gold-trimmed
    for y in range(11, 17):
        for x in range(13, 21):
            for z in range(7, 13):
                if math.hypot(x - cx, z - cz) <= radii.get(y, 0) + 0.4:
                    _clear(g, x, x, y, y, z, z)
        for z in (6, 13):
            for x in range(12, 19):
                st = g.get(x, y, z)
                if st.endswith("_concrete") and not st.startswith("minecraft:light_gray"):
                    _put(g, x, y, z, GD)
    # slit arch head and crowning gold finial
    for z in range(8, 12):
        _put(g, 13, 16, z, GD)
    _put(g, cx, 18, cz, GD)
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        _put(g, cx + dx, 17, cz + dz, GD)

    # ---- telescope pier, equatorial mount and stepped brass tube --------
    for y in range(3, 10):
        _put(g, cx, y, cz, PBA)
    _put(g, cx, 10, cz, GD)
    _put(g, cx + 1, 10, cz, GD)
    for x in range(11, 21):
        yb = 10 + (x - 11) // 2
        for z in (9, 10):
            for y in (yb, yb + 1):
                st = GD if x in (12, 15, 18) else IRON
                _put(g, x, y, z, st)
    for z in (9, 10):
        for y in (14, 15):
            _put(g, 20, y, z, DIAM)
    _put(g, 10, 11, 10, GD)
    _put(g, 10, 11, 9, GD)

    # ---- upper split-level gallery ring (y=5) + staircase ---------------
    for dx in range(-8, 9):
        for dz in range(-8, 9):
            d = math.hypot(dx, dz)
            if 6.0 <= d <= 7.3:
                _put(g, cx + dx, 5, cz + dz, DW)
                if 5.4 <= d <= 6.05:
                    _put(g, cx + dx, 6, cz + dz, BARS)
    # radial copper corbels connecting the gallery to the outer wall
    for ang in range(0, 360, 45):
        rad = math.radians(ang)
        for r in (6.5, 7.0, 7.5):
            _put(g, cx + round(r * math.cos(rad)), 4,
                 cz + round(r * math.sin(rad)), "oxidized_copper")
    # Climb parallel to the west wall, not into the compass rose. The top
    # step and upper gallery both lie at Y=5 and share a two-deep landing.
    _clear(g,4,5,1,3,5,6)
    _clear(g,4,5,5,7,8,13)
    shapes.staircase(g, 4, 1, 7, "south", steps=5, width=2,
                     base="dark_oak", support="oxidized_copper",
                     landing_depth=2, landing_base="dark_oak_planks",
                     clear_headroom=True, railings=False)

    # ---- star-chart instruments, lamps, bookshelves ---------------------
    for x, z in ((5, 13), (15, 13), (15, 7)):
        _put(g, x, 1, z, GD)
        _put(g, x, 2, z, SEA)
    _put(g, 6, 1, 10, "lectern[facing=east,has_book=false,powered=false]")
    _put(g, 14, 1, 10, "cartography_table")
    _put(g, 6, 1, 12, "bookshelf")
    _put(g, 14, 1, 12, "bookshelf")
    _put(g, 6, 1, 8, "bookshelf")
    _put(g, 14, 1, 8, "bookshelf")
    for ang in (45, 135, 225, 315):
        rad = math.radians(ang)
        hx = cx + round(6.4 * math.cos(rad))
        hz = cz + round(6.4 * math.sin(rad))
        _hanging_lamp(g, hx, 9, hz, 2)
    _put(g, cx, 3, cz, GD)
    _put(g, cx, 2, cz, LAB)
    for x in (7,13):
        _put(g,x,1,0,'chiseled_quartz_block')
        _put(g,x,5,0,LAB);_put(g,x,6,0,GD)
    for x in (3,5,15,17):
        _put(g,x,1,1,'chiseled_quartz_block')
        _put(g,x,2,1,'lantern[hanging=false,waterlogged=false]')
    for x,z in ((1,1),(2,1),(18,1),(19,1),(1,2),(19,2)):
        _put(g,x,1,z,'azalea_leaves[distance=7,persistent=true,waterlogged=false]')

    return g


def buildings():
    """Return the two original skylight buildings as self-contained entries."""
    conservatory = _conservatory()
    observatory = _observatory()
    return [
        {
            "id": "buildings.conservatory",
            "name": "铜绿水晶植物温室",
            "description": (
                "维多利亚式多跨玻璃温室：铜绿铸铁骨架与采光拱顶覆盖中央大厅，"
                "两侧退阶玻璃翼楼容纳棕榈花圃与浅水景池，后部设有可登临的木质观景步道，"
                "敞开的拱形门廊直接连通室内花径。"
            ),
            "tags": ["维多利亚", "水晶宫", "温室", "铜绿骨架", "拱顶", "观景步道"],
            "grid": conservatory,
            "entry": (11, 1, 1),
            "target": (11, 5, 15),
        },
        {
            "id": "buildings.observatory",
            "name": "星象观测馆",
            "description": (
                "圆形错层蓝色穹顶天文台：白色石砌圆厅与金色星环标线托起深蓝观星穹顶，"
                "东侧天窗中伸出银灰与黄铜相间的斜指望远镜；室内设抬升观测台、环形回廊与"
                "星图讲台、书柜和海晶灯仪器。"
            ),
            "tags": ["天文台", "蓝色穹顶", "金饰星环", "望远镜", "错层回廊", "观星仪器"],
            "grid": observatory,
            "entry": (10, 1, 1),
            "target": (10, 3, 8),
        },
    ]
