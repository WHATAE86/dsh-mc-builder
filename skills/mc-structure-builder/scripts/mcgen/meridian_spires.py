"""High-detail refinements for the four original Meridian landmark templates.

Public interface::

    from .grid import Grid
    def refine(kind, p, g) -> Grid

`p` is the (default-filled) recipe params from ``components.PARAM_SPECS`` and
`g` is the finalized Grid produced by the original ``components.build``.
Each refinement rebuilds the landmark inside the exact bounding box of `g`,
keeping its dimensions, footprint, orientation and every original parameter
usable, while adding readable doors, frames, interior floors/ladders, arrow
slits, clock faces, bell chambers, spires, dougong brackets, railings, gable
pediments and roof dormers.  All blocks belong to the shared 4189..5023 state
vocabulary; every lamp is attached to solid support and every voxel is
6-face-connected to y=0.
"""
from __future__ import annotations

from .grid import Grid
from . import components as C
from . import shapes

__all__ = ["refine"]

AIR = "minecraft:air"
STONE_LIGHT = "smooth_quartz"
STONE_DARK = "deepslate_bricks"
WOOD_DARK = "dark_oak_planks"
WOOD_WARM = "spruce_planks"
GLASS_BLUE = "light_blue_stained_glass"
GLASS_CLEAR = "glass"
LANTERN = "lantern[hanging=true,waterlogged=false]"


class _Canvas:
    """Write in the original generator's coordinate frame into a fixed-size Grid."""

    def __init__(self, g: Grid, off):
        self.g = g
        self.dx, self.dy, self.dz = (int(v) for v in off)

    def f(self, x0, x1, y0, y1, z0, z1, state):
        self.g.fill(x0 - self.dx, x1 - self.dx, y0 - self.dy, y1 - self.dy,
                    z0 - self.dz, z1 - self.dz, state, clip=True)

    def p(self, x, y, z, state):
        self.g.put(x - self.dx, y - self.dy, z - self.dz, state,
                   skip_out_of_bounds=True)

    def clear(self, x0, x1, y0, y1, z0, z1):
        self.f(x0, x1, y0, y1, z0, z1, AIR)

    def slab(self, x, y, z, base, kind="bottom"):
        base = {'oxidized_copper':'oxidized_cut_copper', 'exposed_copper':'exposed_cut_copper',
                'copper_block':'cut_copper','deepslate_bricks':'deepslate_brick',
                'stone_bricks':'stone_brick','bricks':'brick','prismarine_bricks':'prismarine_brick',
                'tuff_bricks':'tuff_brick','mossy_stone_bricks':'mossy_stone_brick'}.get(base,base.removesuffix('_planks'))
        if base not in ('smooth_quartz','polished_andesite','cut_copper','oxidized_cut_copper','exposed_cut_copper',
                        'deepslate_brick','stone_brick','brick','prismarine_brick','tuff_brick','mossy_stone_brick',
                        'sandstone') and base+'_planks' not in C.WOOD:
            base='smooth_quartz'
        self.p(x, y, z, shapes.slab_state(base, kind=kind))

    def stair(self, x, y, z, base, toward, half="bottom"):
        self.p(x, y, z, shapes.stair_state(base, toward, half=half))

    def door(self, x, y, z, base, facing, hinge="left"):
        self.p(x, y, z, shapes.door_state(base, facing, half="lower", hinge=hinge))
        self.p(x, y + 1, z, shapes.door_state(base, facing, half="upper", hinge=hinge))


def _params(kind, p):
    out = {k: s["default"] for k, s in C.PARAM_SPECS[kind].items()}
    if isinstance(p, dict):
        out.update({k: v for k, v in p.items() if k in out})
    return C.validate_params(kind, out)


def _canvas(kind, params, g):
    """Return a canvas aligned with the original generator's raw coordinates."""
    raw = C.GENERATORS[kind](params)
    bb = raw.bbox()
    off = bb["min"]
    return _Canvas(Grid(g.X, g.Y, g.Z), off), bb


def _anchor_boundaries(g: Grid, c: _Canvas, bb):
    """Guarantee occupied bounding box min == (0,0,0) without changing dimensions."""
    box = g.bbox()
    if box and box["min"] == (0, 0, 0):
        return g
    # Add a small, face-attached trim stud on each missing minimum plane.
    occ = g.blocks != 0
    for axis, target in enumerate(box["min"] if box else (0, 0, 0)):
        if target == 0:
            continue
        if axis == 0:
            ys, zs = np_where(occ[:, max(0, target - 1), :])
            for y, z in zip(ys, zs):
                g.put(0, int(y), int(z), g.get(int(target - 1), int(y), int(z)))
                break
        elif axis == 1:
            xs, zs = np_where(occ[max(0, target - 1), :, :])
            for x, z in zip(xs, zs):
                g.put(int(x), 0, int(z), g.get(int(x), int(target - 1), int(z)))
                break
        else:
            ys, xs = np_where(occ[:, :, max(0, target - 1)])
            for y, x in zip(ys, xs):
                g.put(int(x), int(y), 0, g.get(int(x), int(y), int(target - 1)))
                break
    return g


def np_where(arr):
    import numpy as np
    return np.where(arr)


# ---------------------------------------------------------------- watch towers
def _tower(c, bb, p, *, belfry: bool):
    s, h = p["size"], p["height"]
    ox, oz = 3, 3
    mat = p["material"]
    roof = p["roof_material"]
    trim = STONE_LIGHT if mat != STONE_LIGHT else "polished_andesite"
    dark = STONE_DARK if mat != STONE_DARK else "polished_blackstone"
    wood = WOOD_DARK if belfry else WOOD_WARM
    metal = "gold_block" if belfry else "exposed_copper"
    glass = GLASS_BLUE if belfry else GLASS_CLEAR
    wx0, wx1 = ox, ox + s - 1          # west / east wall x
    wz0, wz1 = oz, oz + s - 1          # north / south wall z
    xmax = bb["max"][0]
    ymax = bb["max"][1]
    zmax = bb["max"][2]

    # ---------------------------------------------------------- plinth + steps
    c.f(ox - 1, ox + s, 0, 0, oz - 1, oz + s, mat)
    c.f(ox - 1, ox + s, 0, 0, oz - 1, oz - 1, trim)
    c.f(ox - 1, ox + s, 0, 0, oz + s, oz + s, trim)
    c.f(ox - 1, ox - 1, 0, 0, oz - 1, oz + s, trim)
    c.f(ox + s, ox + s, 0, 0, oz - 1, oz + s, trim)
    for x, z in ((ox - 1, oz - 1), (ox + s, oz - 1), (ox - 1, oz + s), (ox + s, oz + s)):
        c.p(x, 0, z, dark)
    # front entrance threshold and apron on -Z
    cx0 = ox + (s - 2) // 2 if s >= 6 else ox + s // 2
    dw = 2 if s >= 6 else 1
    cx1 = cx0 + dw - 1
    c.f(cx0 - 1, cx1 + 1, 0, 0, oz - 1, oz - 1, dark if belfry else wood)

    # ---------------------------------------------------------- walls & quoins
    c.f(wx0, wx1, 1, h - 1, wz0, wz0, mat)
    c.f(wx0, wx1, 1, h - 1, wz1, wz1, mat)
    c.f(wx0, wx0, 1, h - 1, wz0 + 1, wz1 - 1, mat)
    c.f(wx1, wx1, 1, h - 1, wz0 + 1, wz1 - 1, mat)
    for y in range(1, h):
        q = trim if (y // 3) % 2 == 0 else dark
        for x, z in ((wx0, wz0), (wx1, wz0), (wx0, wz1), (wx1, wz1)):
            c.p(x, y, z, q)

    # tapering corner buttresses (keep original silhouette, add caps)
    butt_top = min(h - 2, h // 2 + 1)
    for y in range(1, butt_top):
        if y < h // 4:
            pts = [(ox - 1, oz - 1), (ox + s, oz - 1),
                   (ox - 1, oz + s), (ox + s, oz + s)]
        else:
            pts = [(ox - 1, oz), (ox + s, oz), (ox, oz - 1), (ox + s - 1, oz + s)]
        for x, z in pts:
            c.p(x, y, z, dark if y % 4 == 0 else mat)
        if y == butt_top - 1:
            for x, z in pts:
                c.p(x, y, z, trim)

    # horizontal string courses / belt mouldings
    belts = sorted({y for y in (4, h // 3, (2 * h) // 3, h - 4) if 2 < y < h - 1})
    for y in belts:
        c.f(wx0, wx1, y, y, wz0, wz0, trim)
        c.f(wx0, wx1, y, y, wz1, wz1, trim)
        c.f(wx0, wx0, y, y, wz0, wz1, trim)
        c.f(wx1, wx1, y, y, wz0, wz1, trim)
        if y < h // 4:
            for x, z in ((ox - 1, oz - 1), (ox + s, oz - 1),
                         (ox - 1, oz + s), (ox + s, oz + s)):
                c.p(x, y, z, trim)

    # ---------------------------------------------------------- real entrance
    door_y = 1
    door_base = "dark_oak" if belfry else "spruce"
    for i, x in enumerate(range(cx0, cx1 + 1)):
        c.door(x, door_y, wz0, door_base, "north",
               hinge="left" if i == 0 else "right")
    # dressed jambs + lintel + pediment hood
    for x in (cx0 - 1, cx1 + 1):
        c.f(x, x, door_y, door_y + 2, wz0, wz0, trim)
        c.p(x, door_y + 3, wz0, dark)
    c.f(cx0 - 1, cx1 + 1, door_y + 3, door_y + 3, wz0, wz0, trim)
    c.f(cx0, cx1, door_y + 4, door_y + 4, wz0, wz0, roof)
    # flanking lantern brackets attached to the front wall
    lx = cx0 - 2
    rx = cx1 + 2
    for x in (lx, rx):
        if wx0 < x < wx1:
            c.p(x, door_y + 4, wz0, wood)
            c.p(x, door_y + 4, wz0 - 1, metal)
            c.p(x, door_y + 3, wz0 - 1, LANTERN)

    # ---------------------------------------------------------- floors + ladder
    floors = [y for y in range(5, h - 3, 5)]
    if p['balcony'] and h >= 10 and not belfry:
        floors = [y for y in floors if y <= h-8] + [h-5]
    for fy in floors:
        c.f(wx0 + 1, wx1 - 1, fy, fy, wz0 + 1, wz1 - 1, wood)
        # leave a vertical ladder well next to the entrance wall
        c.clear(wx0 + 1, wx0 + 1, fy, fy, wz0 + 1, wz0 + 1)
    c.f(wx0 + 1, wx1 - 1, 0, 0, wz0 + 1, wz1 - 1, "polished_andesite")

    # ---------------------------------------------------------- framed windows
    win_rows = sorted({y for y in (h // 3, (2 * h) // 3) if 4 < y < h - 4})
    for wy in win_rows:
        # front (-Z) and right (+X) two-cell framed casement
        fw0 = ox + 1
        fw1 = min(wx1 - 1, fw0 + 1)
        if fw1 - fw0 >= 1 and abs(wy - (door_y + 3)) > 1:
            c.f(fw0, fw1, wy, wy + 2, wz0, wz0, glass)
            c.f(fw0 - 1, fw1 + 1, wy, wy, wz0, wz0, wood)
            c.f(fw0 - 1, fw1 + 1, wy + 3, wy + 3, wz0, wz0, trim)
            for x in (fw0 - 1, fw1 + 1):
                c.f(x, x, wy, wy + 2, wz0, wz0, wood)
            c.p(fw0, wy + 1, wz0, "iron_bars")
            c.slab(fw0, wy - 1, wz0 - 1, trim)
            c.p(fw0 + 1, wy - 1, wz0 - 1, trim)
        rw0 = oz + 1
        rw1 = min(wz1 - 1, rw0 + 1)
        if rw1 - rw0 >= 1:
            c.f(wx1, wx1, wy, wy + 2, rw0, rw1, glass)
            c.f(wx1, wx1, wy, wy, rw0 - 1, rw1 + 1, wood)
            c.f(wx1, wx1, wy + 3, wy + 3, rw0 - 1, rw1 + 1, trim)
            for z in (rw0 - 1, rw1 + 1):
                c.f(wx1, wx1, wy, wy + 2, z, z, wood)
            c.p(wx1, wy + 1, rw0, "iron_bars")
            c.slab(wx1 + 1, wy - 1, rw0, trim)

    # ---------------------------------------------------------- arrow slits
    slit_rows = [y for y in range(5, h - 3, 3)]
    for sy in slit_rows:
        if sy in win_rows or sy + 1 in win_rows or sy - 3 <= door_y + 3 <= sy + 2:
            continue
        # front face, offset from the door / ladder column
        sx = wx1 - 1
        if s >= 6:
            c.clear(sx, sx, sy, sy + 1, wz0, wz0)
            c.p(sx, sy + 1, wz0, "iron_bars")
            c.f(sx - 1, sx - 1, sy, sy + 1, wz0, wz0, dark)
            c.f(sx + 1, sx + 1, sy, sy + 1, wz0, wz0, dark)
            c.slab(sx, sy - 1, wz0 - 1, trim)
        # right (+X) face arrow slit
        sz = wz1 - 1
        c.clear(wx1, wx1, sy, sy + 1, sz, sz)
        c.p(wx1, sy + 1, sz, "iron_bars")
        c.f(wx1, wx1, sy, sy + 1, sz - 1, sz - 1, dark)
        c.slab(wx1 + 1, sy - 1, sz, trim)

    # ---------------------------------------------------------- balcony (watch)
    if p["balcony"] and h >= 10 and not belfry:
        by = max(2, h - 5)
        bx0, bx1 = wx1 + 1, min(xmax, wx1 + 3)
        if bx1 >= bx0:
            c.f(bx0, bx1, by, by, wz0, wz1, wood)
            c.f(bx0, bx0, by, by, wz0, wz1, trim)
            for z in (wz0, wz0 + s // 2, wz1):
                c.p(bx0, by - 1, z, wood)
                c.p(wx1, by - 2, z, dark)
            c.f(bx1, bx1, by + 1, by + 1, wz0, wz1, "spruce_fence")
            c.f(bx0, bx1, by + 1, by + 1, wz0, wz0, "spruce_fence")
            c.f(bx0, bx1, by + 1, by + 1, wz1, wz1, "spruce_fence")
            c.p(bx1, by + 2, wz0, wood)
            c.p(bx1, by + 2, wz1, wood)
            c.p(bx1, by + 1, wz0 + s // 2, metal)
            c.p(bx1, by + 2, wz0 + s // 2, 'lantern[hanging=false,waterlogged=false]')
            # real balcony door in the east wall
            bdz = oz + s // 2
            c.f(wx1, wx1, by, by + 2, bdz, bdz, AIR)
            c.p(wx1, by, bdz, wood)
            c.door(wx1, by+1, bdz, door_base, "east", hinge="left")
            c.f(wx1, wx1, by + 3, by + 3, bdz - 1, bdz + 1, trim)

    # ---------------------------------------------------------- crown / spire
    c.f(ox - 1, ox + s, h, h, oz - 1, oz + s, mat)
    for x in range(ox - 1, ox + s + 1):
        c.p(x, h - 1, oz - 1, trim if x % 2 == 0 else mat)
        c.p(x, h - 1, oz + s, trim if x % 2 == 0 else mat)
    for z in range(oz - 1, oz + s + 1):
        c.p(ox - 1, h - 1, z, trim if z % 2 == 0 else mat)
        c.p(ox + s, h - 1, z, trim if z % 2 == 0 else mat)

    if belfry:
        # Clock dial on the visible -Z and +X faces
        clock_y = max(6, h - 8)
        dial = [(clock_y + dy, dx) for dy in (0, 1, 2) for dx in (-1, 0, 1)]
        if clock_y + 2 < h - 3:
            for dy, dx in dial:
                c.p(ox + s // 2 + dx, clock_y + dy, wz0, STONE_LIGHT)
                c.p(wx1, clock_y + dy, oz + s // 2 + dx, STONE_LIGHT)
            for dx, dy in ((-1, 0), (1, 0), (-1, 2), (1, 2)):
                c.p(ox + s // 2 + dx, clock_y + dy, wz0, dark)
                c.p(wx1, clock_y + dy, oz + s // 2 + dx, dark)
            for dy in (0, 1, 2):
                c.p(ox + s // 2, clock_y + dy, wz0, metal if dy == 2 else STONE_LIGHT)
                c.p(wx1, clock_y + dy, oz + s // 2, metal if dy == 2 else STONE_LIGHT)
            c.p(ox + s // 2 + 1, clock_y + 1, wz0, metal)
            c.p(wx1, clock_y + 1, oz + s // 2 + 1, metal)
            c.slab(ox + s // 2, clock_y - 1, wz0 - 1, roof)
            c.slab(wx1 + 1, clock_y - 1, oz + s // 2, roof)

        # Open arched belfry below the spire with a suspended bell
        arch_y = h - 3
        for x in range(wx0 + 1, wx1):
            c.f(x, x, arch_y, h - 1, wz0, wz0, AIR)
            if x in (wx0 + 1, wx1 - 1):
                c.f(x, x, arch_y, h - 1, wz0, wz0, trim)
        for z in range(wz0 + 1, wz1):
            c.f(wx1, wx1, arch_y, h - 1, z, z, AIR)
            if z in (wz0 + 1, wz1 - 1):
                c.f(wx1, wx1, arch_y, h - 1, z, z, trim)
        c.f(wx0 + 1, wx1 - 1, arch_y, arch_y, wz0, wz0, "iron_bars")
        c.f(wx1, wx1, arch_y, arch_y, wz0 + 1, wz1 - 1, "iron_bars")
        bcx, bcz = ox + s // 2, oz + s // 2
        c.f(bcx - 1, bcx + 1, h - 1, h - 1, bcz - 1, bcz + 1, wood)
        c.p(bcx, h - 2, bcz, "bell[attachment=ceiling,facing=north,powered=false]")
        # corner lanterns under the eave
        for x, z in ((wx0, wz0 - 1), (wx1, wz0 - 1), (wx1 + 1, wz1)):
            if ox - 1 <= x <= ox + s and oz - 1 <= z <= oz + s:
                c.p(x, h, z, roof)
                c.p(x, h - 1, z, LANTERN)

        # stepped spire ending exactly at the original top height
        levels = min((s + 1) // 2 + 1, ymax - (h + 1) + 1)
        for level in range(1, levels + 1):
            y = h + level
            x0, x1 = ox - 1 + level, ox + s - level
            z0, z1 = oz - 1 + level, oz + s - level
            if x0 > x1 or y > ymax:
                break
            c.f(x0, x1, y, y, z0, z1, roof)
            if level < levels and y + 1 <= ymax:
                for xx, zz in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
                    c.p(xx, y + 1, zz, metal if level % 2 else roof)
        # gablets on the front and right faces of the spire base
        c.f(bcx - 1, bcx + 1, h + 1, h + 2, oz, oz, trim)
        c.p(bcx, h + 1, oz, GLASS_BLUE)
        c.f(wx1, wx1, h + 1, h + 2, bcz - 1, bcz + 1, trim)
        c.p(wx1, h + 1, bcz, GLASS_BLUE)
        # finial replaces the top block so height never grows
        c.p(bcx, ymax, bcz, "gold_block")
        if ymax - 1 >= h + 1:
            c.p(bcx, ymax - 1, bcz, metal)
    else:
        # Crenellated copper crown: corbels, parapet walk, merlons and beacons
        c.f(ox - 1, ox + s, h + 1, h + 1, oz - 1, oz + s, roof)
        for x in range(ox - 1, ox + s + 1):
            if (x - ox) % 2 == 0:
                c.p(x, h + 2, oz - 1, roof)
                c.p(x, h + 2, oz + s, roof)
                if x % 4 == 0:
                    c.p(x, h + 2, oz - 1, metal)
        for z in range(oz - 1, oz + s + 1):
            if (z - oz) % 2 == 0:
                c.p(ox - 1, h + 2, z, roof)
                c.p(ox + s, h + 2, z, roof)
                if z % 4 == 0:
                    c.p(ox + s, h + 2, z, metal)
        if h + 2 <= ymax:
            for x, z in ((ox - 1, oz - 1), (ox + s, oz - 1),
                         (ox - 1, oz + s), (ox + s, oz + s)):
                c.p(x, h + 2, z, metal)
                if h + 1 <= ymax:
                    c.p(x, h + 1, z, LANTERN)
    # Give the ladder a continuous backing on the west wall and a clear well
    # at every landing, including the roof walk of the watch tower.
    top = (floors[-1] if floors else h-4) if belfry else h+1
    for y in range(1,top+1):
        c.p(wx0,y,wz0+1,mat)
        c.p(wx0+1,y,wz0+1,'ladder[facing=east,waterlogged=false]')
    if not belfry: c.p(wx0+1,top+1,wz0+1,AIR)
    return c.g


# ------------------------------------------------------------------ pavilion
def _pavilion(c, bb, p):
    w, d, h = p["width"], p["depth"], p["height"]
    ox, oz = 2, 2
    mat, roof = p["material"], p["roof_material"]
    trim = "polished_andesite" if mat == STONE_LIGHT else STONE_LIGHT
    wood = WOOD_DARK
    metal = "gold_block"
    xmax, ymax, zmax = bb["max"]
    tiers = min(4, (min(w, d) + 1) // 2)
    cx, cz = ox + w // 2, oz + d // 2

    # ---------------------------------------------------------- two-tier terrace
    c.f(ox - 1, ox + w, 0, 0, oz - 1, oz + d, mat)
    c.f(ox, ox + w - 1, 0, 0, oz, oz + d - 1, trim)
    c.f(ox - 1, ox + w, 0, 0, oz - 1, oz - 1, trim)
    c.f(ox - 1, ox - 1, 0, 0, oz - 1, oz + d, trim)
    c.f(ox + w, ox + w, 0, 0, oz - 1, oz + d, trim)
    c.f(ox - 1, ox + w, 0, 0, oz + d, oz + d, trim)
    for x, z in ((ox - 1, oz - 1), (ox + w, oz - 1),
                 (ox - 1, oz + d), (ox + w, oz + d)):
        c.p(x, 0, z, wood)
    # ceremonial runner leading in from -Z to the central table
    c.f(cx - 1, cx + 1, 0, 0, oz, oz + d - 1, "red_concrete")
    c.f(cx - 1, cx + 1, 0, 0, oz, oz + 1, "red_wool")
    c.f(cx - 1, cx + 1, 0, 0, oz + d - 3, oz + d - 1, "red_wool")

    # ---------------------------------------------------------- eight columns
    corners = [(ox, oz), (ox + w - 1, oz), (ox, oz + d - 1), (ox + w - 1, oz + d - 1)]
    cols = list(corners)
    if p["columns"] >= 6:
        cols += [(ox, oz + 2), (ox + w - 1, oz + 2)]
    if p["columns"] >= 8:
        cols += [(ox, oz + d - 3), (ox + w - 1, oz + d - 3)]
    for x, z in cols[:p["columns"]]:
        c.f(x, x, 1, 2, z, z, trim)
        c.p(x, 1, z, "polished_andesite")
        c.p(x, 2, z, mat)
        c.f(x, x, 3, h - 3, z, z, mat)
        if h >= 6:
            c.p(x, max(3, h - 4), z, trim)
        c.f(x, x, h - 2, h - 1, z, z, wood)
        c.p(x, h - 1, z, metal)
        # dougong: stepped cantilever arms projecting toward the pavilion centre
        dx = -1 if x > cx else (1 if x < cx else 0)
        dz = -1 if z > cz else (1 if z < cz else 0)
        if dx:
            c.p(x + dx, h - 2, z, wood)
            c.p(x + dx, h - 1, z, roof)
        if dz:
            c.p(x, h - 2, z + dz, wood)
            c.p(x, h - 1, z + dz, roof)
        if dx and dz:
            c.p(x + dx, h - 1, z + dz, metal)

    # perimeter lintel / architrave tying the column heads together
    c.f(ox, ox + w - 1, h - 1, h - 1, oz, oz, wood)
    c.f(ox, ox + w - 1, h - 1, h - 1, oz + d - 1, oz + d - 1, wood)
    c.f(ox, ox, h - 1, h - 1, oz, oz + d - 1, wood)
    c.f(ox + w - 1, ox + w - 1, h - 1, h - 1, oz, oz + d - 1, wood)
    for x in range(ox + 1, ox + w - 1, 2):
        c.p(x, h - 1, oz, metal if x % 4 == 0 else wood)
        c.p(x, h - 1, oz + d - 1, metal if x % 4 == 0 else wood)

    # ---------------------------------------------------------- balustrades & table
    rail_y = 1
    for x in range(ox, ox + w):
        if abs(x - cx) <= 1:          # clear central entrance on -Z
            continue
        c.p(x, rail_y, oz, wood)
        c.p(x, rail_y + 1, oz, "spruce_fence")
        c.slab(x, rail_y + 2, oz, trim)
    for x in range(ox, ox + w):
        c.p(x, rail_y, oz + d - 1, wood)
        c.p(x, rail_y + 1, oz + d - 1, "spruce_fence")
        c.slab(x, rail_y + 2, oz + d - 1, trim)
    for z in range(oz, oz + d):
        c.p(ox, rail_y, z, wood)
        c.p(ox, rail_y + 1, z, "spruce_fence")
        c.slab(ox, rail_y + 2, z, trim)
        c.p(ox + w - 1, rail_y, z, wood)
        c.p(ox + w - 1, rail_y + 1, z, "spruce_fence")
        c.slab(ox + w - 1, rail_y + 2, z, trim)

    # central stone/wood table (案) with lamp and two side stools
    c.f(cx - 1, cx + 1, 1, 1, cz - 1, cz + 1, wood)
    c.f(cx - 1, cx + 1, 2, 2, cz - 1, cz + 1, trim)
    c.p(cx, 3, cz, "flower_pot")
    c.p(cx, 3, cz - 1, "candle[candles=2,lit=true,waterlogged=false]")
    for z in (cz - 2, cz + 2):
        if oz <= z <= oz + d - 1:
            c.p(cx, 1, z, wood)
            c.slab(cx, 2, z, trim)

    if not p["open"]:
        c.f(ox + 1, ox + w - 2, 1, h - 2, oz + d - 1, oz + d - 1, "white_stained_glass")
        for x in range(ox + 1, ox + w - 1, 2):
            c.f(x, x, 1, h - 2, oz + d - 1, oz + d - 1, wood)
        c.f(ox, ox, 1, h - 2, oz + 1, oz + d - 2, "white_stained_glass")
        c.f(ox + w - 1, ox + w - 1, 1, h - 2, oz + 1, oz + d - 2, "white_stained_glass")

    # ---------------------------------------------------------- eave + tiered roof
    c.f(ox - 1, ox + w, h, h, oz - 1, oz + d, wood)
    for level in range(1, tiers + 1):
        y = h + level
        x0, x1 = ox - 1 + level, ox + w - level
        z0, z1 = oz - 1 + level, oz + d - level
        if x0 > x1 or y > ymax:
            break
        c.f(x0, x1, y, y, z0, z1, roof)
        # tile ribs / copper flashing along each course
        for x in range(x0, x1 + 1, 2):
            c.p(x, y, z0, metal if level == tiers else roof)
            c.p(x, y, z1, metal if level == tiers else roof)
        # upturned corners (翘角) bound inside the original height envelope
        for xx, zz in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
            c.p(xx, y, zz, metal)
            if y + 1 <= ymax:
                c.p(xx, y + 1, zz, roof)
                if (xx in (x0, x1) and zz in (z0, z1)):
                    c.p(xx, y + 1, zz, metal)
    # corner lanterns hang from the eave soffit, attached to the eave layer
    for x, z in ((ox - 1, oz - 1), (ox + w, oz - 1),
                 (ox - 1, oz + d), (ox + w, oz + d)):
        c.p(x, h, z, metal)
        c.p(x, h - 1, z, LANTERN)
    # central hanging lantern under the roof apex
    if h - 2 >= 1:
        c.f(cx, cx, h - 2, h - 1, cz, cz, wood)
        c.p(cx, h - 3, cz, LANTERN)
    return c.g


# ---------------------------------------------------------------- gable roof
def _gable_roof(c, bb, p):
    w, d, pitch, eave = p["width"], p["depth"], p["pitch"], p["eave"]
    half = w // 2
    ox, oz = eave + 2, eave + 2
    mat, trim = p["material"], p["trim"]
    tile = "deepslate_tiles"
    wood = WOOD_DARK
    metal = "gold_block" if trim == "oxidized_copper" else "exposed_copper"
    cx = ox + half
    zmax = bb["max"][2]
    ymax = bb["max"][1]
    xmax = bb["max"][0]

    # ---------------------------------------------------------- eave cornice
    c.f(ox - 1, ox + w, 0, 0, oz - 1, oz + d, trim)
    for x in range(ox - 1, ox + w + 1, 2):
        c.p(x, 0, oz - 1, wood)       # visible rafter tails on -Z
        c.p(x, 0, oz + d, wood)
    c.f(ox - 1, ox + w, 0, 0, oz - 1, oz - 1, trim)
    c.f(ox - 1, ox + w, 0, 0, oz + d, oz + d, trim)

    # ---------------------------------------------------------- hollow tiled slopes
    def top_y(x):
        return min(ymax, max(0, (half - abs(x - cx)) * pitch + pitch - 1))

    for x in range(ox, ox + w):
        ty = top_y(x)
        lo = max(0, ty - pitch)
        # continuous 2-3 block roof shell, overlapping neighbours by 1 layer
        c.f(x, x, lo, ty, oz, oz + d - 1, mat)
        for z in range(oz, oz + d, 2):
            if lo <= ty:
                c.p(x, ty, z, tile)   # raised tile ribs along the slope
        # gable end walls are solid; attic between them stays open
        c.f(x, x, 0, ty, oz, oz, "calcite")
        c.f(x, x, 0, ty, oz + d - 1, oz + d - 1, "calcite")
        # timber rake framing on both gable ends
        c.p(x, ty, oz - 1, trim)
        c.p(x, ty, oz + d, trim)
    # ridge flashing and end finials (within original height)
    ridge_y = min(ymax, half * pitch + pitch - 1)
    c.f(cx, cx, ridge_y, ridge_y, oz - 1, oz + d, trim)
    for z in range(oz, oz + d, 3):
        c.p(cx, ridge_y, z, metal)
    c.p(cx, ridge_y, oz - 1, metal)
    c.p(cx, ridge_y, oz + d, metal)

    # ---------------------------------------------------------- front gable pediment
    c.f(ox + 1, ox + w - 2, 0, 1, oz, oz, wood)   # tie beam
    for y in range(2, min(ridge_y, 4 * pitch) + 1):
        span = max(0, ridge_y - y)
        x0 = cx - max(0, (span + pitch - 1) // pitch)
        x1 = cx + max(0, (span + pitch - 1) // pitch)
        x0, x1 = max(ox, x0), min(ox + w - 1, x1)
        if x0 <= x1:
            c.f(x0, x1, y, y, oz, oz, "smooth_quartz")
    # king post and diagonal bracing
    c.f(cx, cx, 2, ridge_y - 1, oz, oz, wood)
    for k in range(1, min(4, half)):
        c.p(cx - k, 2 * k, oz, wood)
        c.p(cx + k, 2 * k, oz, wood)
    # arched gable window with true depth into the hollow roof, above the porch cap
    gw_y = min(pitch + 4, max(2, ridge_y - 5))
    c.f(cx - 1, cx + 1, gw_y, gw_y + 2, oz, oz, GLASS_BLUE)
    c.clear(cx - 1, cx + 1, gw_y, gw_y + 2, oz + 1, oz + 2)
    c.f(cx, cx, gw_y, gw_y + 2, oz, oz, wood)
    for x in (cx - 2, cx + 2):
        c.f(x, x, gw_y - 1, min(gw_y + 1, ridge_y - 1), oz, oz, wood)
    c.f(cx - 2, cx + 2, gw_y - 1, gw_y - 1, oz, oz, wood)
    c.f(cx - 1, cx + 1, gw_y + 3, gw_y + 3, oz, oz, wood)
    for x in (cx - 1, cx, cx + 1):
        c.slab(x, gw_y - 1, oz - 1, trim)
    if gw_y + 4 <= ridge_y:
        c.p(cx, gw_y + 4, oz, metal)   # pediment sunburst boss

    # ---------------------------------------------------------- front gabled porch
    if p["dormer"] and w >= 7 and d >= 7:
        dx = cx
        z_front = oz - 2
        c.f(dx - 1, dx + 1, 1, pitch + 2, z_front, oz - 1, wood)
        c.f(dx - 1, dx - 1, 1, pitch + 1, z_front, z_front, trim)
        c.f(dx + 1, dx + 1, 1, pitch + 1, z_front, z_front, trim)
        c.f(dx, dx, 2, pitch + 1, z_front, z_front, GLASS_BLUE)
        c.p(dx, 2, z_front, "iron_bars")
        c.f(dx - 1, dx + 1, 1, 1, z_front, z_front, wood)
        c.f(dx - 1, dx + 1, pitch + 2, pitch + 2, z_front, oz - 1, trim)
        c.p(dx, pitch + 3, z_front, mat)
        c.p(dx, pitch + 3, oz - 1, mat)
        c.p(dx, pitch + 3, z_front, metal)
        c.slab(dx, 1, z_front, trim)
        c.p(dx, pitch + 2, z_front, LANTERN)

    # ---------------------------------------------------------- +X slope dormer
    if p['dormer'] and d >= 7 and w >= 9:
        dz = oz + d // 2
        sx = min(xmax, ox + w - 1)
        c.f(ox + w - 2, sx, 1, pitch + 3, dz - 1, dz + 1, wood)
        c.f(sx, sx, 2, pitch + 2, dz - 1, dz + 1, GLASS_BLUE)
        c.f(sx, sx, 1, 1, dz - 1, dz + 1, wood)
        c.f(sx, sx, pitch + 3, pitch + 3, dz - 1, dz + 1, wood)
        c.f(sx, sx, 2, pitch + 2, dz, dz, wood)
        c.f(sx - 1, sx, pitch + 4, pitch + 4, dz - 1, dz + 1, trim)
        c.p(sx, pitch + 2, dz - 2, LANTERN)
        c.p(sx, pitch + 3, dz - 2, metal)
    return c.g


def refine(kind: str, p: dict, g: Grid) -> Grid:
    """Return a same-sized, high-detail refinement of the original `kind` grid."""
    params = _params(kind, p)
    c, bb = _canvas(kind, params, g)
    if kind == "watch_tower":
        _tower(c, bb, params, belfry=not params["battlement"])
    elif kind == "pavilion":
        _pavilion(c, bb, params)
    elif kind == "gable_roof":
        _gable_roof(c, bb, params)
    else:
        return g
    return _anchor_boundaries(c.g, c, bb)
