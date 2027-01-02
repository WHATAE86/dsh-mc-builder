"""Orientation-safe placement helpers for stairs, doors, trapdoors, beds, tall plants and pillars.

Use these helpers instead of hand-writing block states for orientation-sensitive blocks:
a single wrong `facing`/`axis`/`half` value makes stairs point the wrong way, doors split,
beds break or logs lie flat.  Directions (`north/south/east/west`) are world directions:
  north = -Z, south = +Z, west = -X, east = +X.

Key semantics (Java Edition):
  * stairs (half=bottom): `facing` is the full-block/high side direction == the direction you
    climb toward.  A flight that climbs north uses facing=north on every step.
  * door: `facing` is the direction the player faces when placing it; the door's front faces
    the opposite side. `half=lower` and `half=upper` must be placed as a pair with the same
    facing/hinge/open/powered values.
  * trapdoor: `facing` is the side it is attached/hinged to (the clicked face direction).
  * bed: `facing` is the direction from the foot part toward the head part.
  * tall plants (sunflower/lilac/rose_bush/peony/tall_grass/large_fern/pitcher_plant):
    lower + upper parts in a vertical pair.
  * logs / pillars / chains: `axis` must match how the block is laid (y = vertical column).
"""
from __future__ import annotations

DIRECTIONS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
STEPS_WORDS = ("bottom", "top")
STAIR_SHAPES = ("straight", "inner_left", "inner_right", "outer_left", "outer_right")


def _ns(base: str) -> str:
    b = base.strip()
    if ":" not in b:
        b = "minecraft:" + b
    return b


def _with_suffix(base: str, suffix: str) -> str:
    b = _ns(base)
    if b.endswith(suffix):
        return b
    return b + suffix


def _bool(v) -> str:
    return "true" if v else "false"


def _check_dir(d: str) -> tuple[int, int]:
    if d not in DIRECTIONS:
        raise ValueError(f"direction must be one of {tuple(DIRECTIONS)}, got {d!r}")
    return DIRECTIONS[d]


def _check_in(g, x, y, z, what="block"):
    if not (0 <= x < g.X and 0 <= y < g.Y and 0 <= z < g.Z):
        raise IndexError(f"{what} ({x},{y},{z}) is outside grid {g.X}x{g.Y}x{g.Z}")


# --------------------------------------------------------------------------- state builders
def stair_state(base: str, toward: str, *, half: str = "bottom", shape: str = "straight",
                waterlogged: bool = False) -> str:
    """State string for a stair (or non-full stair-like block) climbing toward `toward`.

    half='bottom' (default): `toward` is the ascent direction (full-block/high side faces it).
    half='top': upside-down stair; facing still names the full-block side.
    """
    _check_dir(toward)
    if half not in STEPS_WORDS:
        raise ValueError("half must be 'bottom' or 'top'")
    if shape not in STAIR_SHAPES:
        raise ValueError(f"shape must be one of {STAIR_SHAPES}")
    b = _with_suffix(base, "_stairs")
    return f"{b}[facing={toward},half={half},shape={shape},waterlogged={_bool(waterlogged)}]"


def slab_state(base: str, *, kind: str = "bottom", waterlogged: bool = False) -> str:
    if kind not in ("top", "bottom", "double"):
        raise ValueError("kind must be top/bottom/double")
    b = _with_suffix(base, "_slab")
    if b.rsplit(":", 1)[-1] in ("stone", "smooth_stone", "sandstone", "red_sandstone", "cobblestone",
                                "mossy_cobblestone", "brick", "quartz", "nether_brick", "red_nether_brick",
                                "purpur", "prismarine", "dark_prismarine", "end_stone_brick", "mud_brick"):
        # vanilla ids: stone_slab, smooth_stone_slab, brick_slab, quartz_slab ... (regular `_slab` is right)
        pass
    return f"{b}[type={kind},waterlogged={_bool(waterlogged)}]"


def door_state(base: str, facing: str, *, half: str = "lower", hinge: str = "left",
               open: bool = False, powered: bool = False, waterlogged: bool = False) -> str:
    _check_dir(facing)
    if half not in ("lower", "upper"):
        raise ValueError("half must be lower/upper")
    if hinge not in ("left", "right"):
        raise ValueError("hinge must be left/right")
    b = _with_suffix(base, "_door")
    # Java doors, unlike trapdoors, have no waterlogged property.
    extra = "" if b.startswith("minecraft:") else f",waterlogged={_bool(waterlogged)}"
    return (f"{b}[facing={facing},half={half},hinge={hinge},open={_bool(open)},"
            f"powered={_bool(powered)}{extra}]")


def trapdoor_state(base: str, facing: str = "north", *, half: str = "top", open: bool = False,
                   powered: bool = False, waterlogged: bool = False) -> str:
    _check_dir(facing)
    if half not in ("top", "bottom"):
        raise ValueError("half must be top/bottom")
    b = _with_suffix(base, "_trapdoor")
    return (f"{b}[facing={facing},half={half},open={_bool(open)},powered={_bool(powered)},"
            f"waterlogged={_bool(waterlogged)}]")


def bed_state(base: str, facing: str, *, part: str = "foot") -> str:
    _check_dir(facing)
    if part not in ("foot", "head"):
        raise ValueError("part must be foot/head")
    b = _with_suffix(base, "_bed")
    return f"{b}[facing={facing},occupied=false,part={part}]"


def axis_state(base: str, axis: str = "y", *, waterlogged: bool | None = None) -> str:
    if axis not in ("x", "y", "z"):
        raise ValueError("axis must be x/y/z")
    b = _ns(base)
    extra = "" if waterlogged is None else f",waterlogged={_bool(waterlogged)}"
    return f"{b}[axis={axis}{extra}]"


# --------------------------------------------------------------------------- placement helpers
def stairs(g, x: int, y: int, z: int, base: str, toward: str, *, half: str = "bottom",
           shape: str = "straight", waterlogged: bool = False) -> str:
    """Place one stair at (x,y,z); `toward` is the ascent / full-block side direction."""
    state = stair_state(base, toward, half=half, shape=shape, waterlogged=waterlogged)
    g.put(x, y, z, state)
    return state


stair = stairs


def toward_vector(dx: float, dz: float) -> str:
    """Nearest cardinal direction (north/south/east/west) for a high-side vector."""
    if dx == 0 and dz == 0:
        raise ValueError("direction vector must be non-zero")
    if abs(dx) >= abs(dz):
        return "east" if dx > 0 else "west"
    return "south" if dz > 0 else "north"


def stairs_toward_point(g, x: int, y: int, z: int, base: str, px: float, pz: float, *,
                        half: str = "bottom", shape: str = "straight",
                        waterlogged: bool = False) -> str:
    """Stair whose full-block/high side faces toward point (px, pz) using the dominant axis.

    Ideal for circular/curved roof rings and round tower eaves: pass the centre of the
    circle so each stair's facing points inward/up-slope consistently.
    """
    toward = toward_vector(px - x, pz - z)
    return stairs(g, x, y, z, base, toward, half=half, shape=shape, waterlogged=waterlogged)


def slab(g, x: int, y: int, z: int, base: str, *, kind: str = "bottom", waterlogged: bool = False) -> str:
    state = slab_state(base, kind=kind, waterlogged=waterlogged)
    g.put(x, y, z, state)
    return state


def stair_flight(g, x: int, y: int, z: int, toward: str, steps: int, base: str, *,
                 across: str = "x", width: int = 1, shape: str = "straight",
                 waterlogged: bool = False) -> list[tuple[int, int, int]]:
    """Build a straight bottom-half stair flight that climbs toward `toward`.

    * (x, y, z) is the lowest step's cell at the minimum `across` coordinate.
    * each next step is +1 along `toward` horizontally and +1 in y;
    * `across` ('x' or 'z') must be perpendicular to `toward`; `width` cells extend toward +across;
    Everything shares the same facing == `toward`, so mirrored flights cannot disagree.
    Returns the list of stair coordinates.
    """
    dx, dz = _check_dir(toward)
    if across not in ("x", "z"):
        raise ValueError("across must be 'x' or 'z'")
    if (across == "x" and dx != 0) or (across == "z" and dz != 0):
        raise ValueError(f"across={across!r} must be perpendicular to toward={toward!r}")
    if steps < 1 or width < 1:
        raise ValueError("steps and width must be >= 1")
    state = stair_state(base, toward, half="bottom", shape=shape, waterlogged=waterlogged)
    placed = []
    for i in range(steps):
        sx, sy, sz = x + dx * i, y + i, z + dz * i
        for j in range(width):
            px, py, pz = (sx + j, sy, sz) if across == "x" else (sx, sy, sz + j)
            g.put(px, py, pz, state)
            placed.append((px, py, pz))
    return placed


def door(g, x: int, y: int, z: int, base: str, facing: str, *, hinge: str = "left",
         open: bool = False, powered: bool = False, waterlogged: bool = False) -> str:
    """Place a full two-block door: lower part at y, upper part at y+1 with identical
    facing/hinge/open/powered. Vanilla doors ignore waterlogged. Returns the lower state."""
    _check_in(g, x, y, z, "door lower")
    _check_in(g, x, y + 1, z, "door upper")
    low = door_state(base, facing, half="lower", hinge=hinge, open=open, powered=powered, waterlogged=waterlogged)
    up = door_state(base, facing, half="upper", hinge=hinge, open=open, powered=powered, waterlogged=waterlogged)
    g.put(x, y, z, low)
    g.put(x, y + 1, z, up)
    return low


def trapdoor(g, x: int, y: int, z: int, base: str, facing: str = "north", *, half: str = "top",
             open: bool = False, powered: bool = False, waterlogged: bool = False) -> str:
    state = trapdoor_state(base, facing, half=half, open=open, powered=powered, waterlogged=waterlogged)
    g.put(x, y, z, state)
    return state


def bed(g, x: int, y: int, z: int, base: str, facing: str, *, color: str = "") -> str:
    """Place a bed with its foot at (x,y,z) and head one block toward `facing`.

    `base` may be 'red_bed' or just 'red'; `color` is accepted as an alias.
    """
    dx, dz = _check_dir(facing)
    hx, hz = x + dx, z + dz
    _check_in(g, x, y, z, "bed foot")
    _check_in(g, hx, y, hz, "bed head")
    b = _ns(base or color)
    if not b.endswith("_bed"):
        b += "_bed"
    g.put(x, y, z, bed_state(b, facing, part="foot"))
    g.put(hx, y, hz, bed_state(b, facing, part="head"))
    return b


TALL_PLANTS = {"sunflower", "lilac", "rose_bush", "peony", "tall_grass", "large_fern", "pitcher_plant"}


def tall_plant(g, x: int, y: int, z: int, base: str, *, waterlogged: bool = False) -> str:
    """Place a two-block-tall plant. Vanilla tall flowers ignore waterlogged."""
    b = _ns(base)
    name = b.rsplit(":", 1)[-1]
    if name not in TALL_PLANTS:
        raise ValueError(f"not a known two-block plant: {name}; known: {sorted(TALL_PLANTS)}")
    _check_in(g, x, y, z, "plant lower")
    _check_in(g, x, y + 1, z, "plant upper")
    extra = "" if b.startswith("minecraft:") else f",waterlogged={_bool(waterlogged)}"
    g.put(x, y, z, f"{b}[half=lower{extra}]")
    g.put(x, y + 1, z, f"{b}[half=upper{extra}]")
    return b


def axis_fill(g, x0: int, x1: int, y0: int, y1: int, z0: int, z1: int, base: str, axis: str = "y",
              *, waterlogged: bool | None = None) -> str:
    """Fill an inclusive box with an axis block (log / pillar / chain / basalt ...) using the
    correct `axis` for the beam direction: vertical column -> 'y', east-west -> 'x', north-south -> 'z'."""
    state = axis_state(base, axis, waterlogged=waterlogged)
    g.fill(x0, x1, y0, y1, z0, z1, state)
    return state


def pillar(g, x: int, z: int, y0: int, y1: int, base: str, *, waterlogged: bool | None = None) -> str:
    """Vertical axis block column at (x,z) from y0..y1 (axis=y)."""
    if y1 < y0:
        y0, y1 = y1, y0
    return axis_fill(g, x, x, y0, y1, z, z, base, "y", waterlogged=waterlogged)


# --------------------------------------------------------------------------- architecture helpers
def _landing_block(base: str) -> str:
    """Convert a stair prefix or stair ID to its full-block counterpart."""
    namespace, name = _ns(base).removesuffix("_stairs").split(":", 1)
    if namespace == "minecraft":
        if name in {"oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove",
                    "cherry", "pale_oak", "bamboo", "crimson", "warped"}:
            name += "_planks"
        elif name == "brick" or name.endswith(("_brick", "_tile")):
            name += "s"
        elif name in {"quartz", "purpur"}:
            name += "_block"
    return f"{namespace}:{name}"


def staircase(g, x: int, y: int, z: int, toward: str, steps: int, width: int, base: str, *,
              across: str | None = None, landing_depth: int = 2, landing_base: str | None = None,
              support: str | None = None, railings: bool = False, railing_base: str = "oak_fence",
              clear_headroom: bool = True, waterlogged: bool = False) -> dict:
    """Build a real, walkable, player-scale staircase (C6/C7 compliant).

    (x, y, z) is the lowest stair block cell at the minimum `across` coordinate.
    `toward` is the ascent direction. `width` cells extend toward +across.
    - bottom-half stair blocks, every step +1 along `toward` and +1 in y (facing=toward);
    - `support` (e.g. "stone_bricks"): places one solid support block directly under every
      step above the first (a stepped stringer, NOT a solid wedge wall under the whole
      flight); the lowest step relies on the existing floor at y-1;
    - `landing_depth` (>0): full-block landing at the top stair's y level, extending
      `landing_depth` cells forward and `width` cells across. Material priority:
      landing_base, support, then the full block matching base (e.g. oak -> oak_planks);
    - `railings=True`: add a supported rail at y+1 one cell outside each edge;
    - `clear_headroom=True`: clears the 2 cells above every stair/landing so a 1.8-tall
      player can actually walk up (use False only when you have already carved the well).
    Returns {"stairs": [...], "landing": [...], "railings": [...]}.
    """
    dx, dz = _check_dir(toward)
    if across is None:
        across = "z" if dx != 0 else "x"
    if across not in ("x", "z"):
        raise ValueError("across must be 'x' or 'z'")
    if (across == "x" and dx != 0) or (across == "z" and dz != 0):
        raise ValueError(f"across={across!r} must be perpendicular to toward={toward!r}")
    if steps < 1 or width < 1:
        raise ValueError("steps and width must be >= 1")
    ax, az = (1, 0) if across == "x" else (0, 1)
    state = stair_state(base, toward, half="bottom", shape="straight", waterlogged=waterlogged)
    stairs_cells, landing_cells, rail_cells = [], [], []
    lb = landing_base or support or _landing_block(base)
    for i in range(steps + max(0, landing_depth or 0)):
        on_flight = i < steps
        sx, sy, sz = x + dx * i, y + min(i, steps - 1), z + dz * i
        cells = stairs_cells if on_flight else landing_cells
        for j in range(width):
            px, pz = sx + ax * j, sz + az * j
            g.put(px, sy, pz, state if on_flight else lb)
            cells.append((px, sy, pz))
            if support and on_flight and i > 0:
                g.put(px, sy - 1, pz, support)
            if clear_headroom:
                for cy in (sy + 1, sy + 2):
                    g.put(px, cy, pz, "minecraft:air", skip_out_of_bounds=True)
        if railings:
            for side in (-1, width):
                rx, rz = sx + ax * side, sz + az * side
                if g.in_bounds(rx, sy + 1, rz):
                    if g.get(rx, sy, rz) == "minecraft:air":
                        g.put(rx, sy, rz, support or lb)
                    g.put(rx, sy + 1, rz, railing_base)
                    rail_cells.append((rx, sy + 1, rz))
    return {"stairs": stairs_cells, "landing": landing_cells, "railings": rail_cells}


def _door_axis(facing: str, count: int) -> str:
    if not 1 <= count <= 4:
        raise ValueError("use 1–4 door panels; for wider entrances use gate='open' or 'bars'")
    dx, _ = _check_dir(facing)
    return "z" if dx else "x"


def double_door(g, x: int, y: int, z: int, base: str, facing: str, *, axis: str | None = None,
                count: int = 2, open: bool = False, powered: bool = False) -> list[str]:
    """Place 1–4 door panels (default 2 = grand double door) side by side.

    axis='x': doors at (x+i, y..y+1, z); axis='z': doors at (x, y..y+1, z+i).
    The wall opening must already be cleared to at least count x 2 cells.
    By default the axis is perpendicular to facing; paired hinges sit at the outer edges.
    Returns the lower states.
    """
    expected_axis = _door_axis(facing, count)
    if axis is None:
        axis = expected_axis
    if axis not in ("x", "z") or (count > 1 and axis != expected_axis):
        raise ValueError("door axis must be x or z and perpendicular to facing")
    # Looking south or west, increasing the wall coordinate goes to the player's left.
    hinges = ("right", "left") if count > 1 and facing in ("south", "west") else ("left", "right")
    states = []
    for i in range(count):
        hinge = hinges[i % 2]
        dx, dz = (i, 0) if axis == "x" else (0, i)
        states.append(door(g, x + dx, y, z + dz, base, facing, hinge=hinge, open=open, powered=powered))
    return states


def archway(g, x0: int, y0: int, z0: int, width: int, height: int, *, axis: str = "x",
            depth: int = 1, style: str = "round", fill: str | None = None,
            waterlogged: bool = False) -> list[tuple[int, int, int]]:
    """Carve (or fill) an arched opening through a wall.

    axis='x': opening spans x0..x0+width-1, wall thickness runs along z0..z0+depth-1;
    axis='z': opening spans z0..z0+width-1, wall thickness runs along x0..x0+depth-1.
    `fill=None` clears to air; pass a block state (e.g. "glass") to fill with glazing.
    Use this for grand entrance arches / arcades / window openings; combine with
    `double_door` of matching width for a proportional entrance.
    Returns the placed cells.
    """
    from .curves import arch_offsets
    if axis not in ("x", "z"):
        raise ValueError("axis must be x or z")
    if depth < 1:
        raise ValueError("depth must be >= 1")
    mask = arch_offsets(width, height, style)
    state = fill if fill is not None else "minecraft:air"
    cells = []
    for du, dy in mask:
        for d in range(depth):
            if axis == "x":
                px, py, pz = x0 + du, y0 + dy, z0 + d
            else:
                px, py, pz = x0 + d, y0 + dy, z0 + du
            g.put(px, py, pz, state)
            cells.append((px, py, pz))
    return cells


def grand_entrance(g, center: float, y0: int, wall_coord: int, width: int, height: int, *,
                   axis: str = "x", facing: str | None = None, style: str = "round",
                   gate: str = "auto", door_base: str = "dark_oak", gate_base: str = "iron_bars",
                   frame_base: str | None = None, depth: int = 1, door_height: int = 2,
                   open_doors: bool = False) -> dict:
    """Build a centered, proportional grand entrance (arch + gate + optional frame).

    `center` is the geometric centre along the wall axis in block coordinates (block i spans
    [i, i+1)); for even widths pass an integer centre (e.g. 16.0), for odd widths a half-integer
    (e.g. 16.5). For axis='x' the wall runs along x at z=wall_coord; for axis='z' it runs along
    z at x=wall_coord. Default door facing is south on x walls and east on z walls.
    `gate`:
      * "doors": place 1–4 door panels filling the opening width (2-high);
      * "bars" / "portcullis": fill the lower `door_height` rows with gate_base (iron bars etc.);
      * "open": leave the arch as an open passage / porch;
      * "auto" (default): doors when width <= 2, otherwise open.
    `frame_base`: optional block (e.g. "stone_bricks") for two side pilasters and a lintel
    around the opening.
    Returns {"opening": [...], "doors": [...], "frame": [...], "start": int}.
    """
    if axis not in ("x", "z"):
        raise ValueError("axis must be x or z")
    if gate not in ("auto", "doors", "open", "bars", "portcullis"):
        raise ValueError("gate must be auto/doors/open/bars/portcullis")
    if width < 1 or height < 2:
        raise ValueError("width >= 1 and height >= 2 required")
    mode = gate
    if mode == "auto":
        mode = "doors" if width <= 2 else "open"
    if mode == "doors":
        if facing is None:
            facing = "south" if axis == "x" else "east"
        if _door_axis(facing, width) != axis:
            raise ValueError("door facing must be perpendicular to the wall axis")
    start = int(round(center - width / 2.0))
    if axis == "x":
        opening = archway(g, start, y0, wall_coord, width, height, axis="x", depth=depth, style=style, fill=None)
    else:
        opening = archway(g, wall_coord, y0, start, width, height, axis="z", depth=depth, style=style, fill=None)
    doors_cells = []
    if mode == "doors":
        x, z = (start, wall_coord) if axis == "x" else (wall_coord, start)
        doors_cells = double_door(g, x, y0, z, door_base, facing, axis=axis, count=width, open=open_doors)
    elif mode in ("bars", "portcullis"):
        gh = min(int(door_height), height)
        for dy in range(gh):
            for i in range(width):
                if axis == "x":
                    g.put(start + i, y0 + dy, wall_coord, gate_base)
                else:
                    g.put(wall_coord, y0 + dy, start + i, gate_base)
    frame_cells = []
    if frame_base:
        for dy in range(height + 1):
            for side in (start - 1, start + width):
                if axis == "x":
                    g.put(side, y0 + dy, wall_coord, frame_base, skip_out_of_bounds=True)
                else:
                    g.put(wall_coord, y0 + dy, side, frame_base, skip_out_of_bounds=True)
                frame_cells.append((side, y0 + dy))
        for i in range(start - 1, start + width + 1):
            if axis == "x":
                g.put(i, y0 + height, wall_coord, frame_base, skip_out_of_bounds=True)
            else:
                g.put(wall_coord, y0 + height, i, frame_base, skip_out_of_bounds=True)
            frame_cells.append((i, y0 + height))
    return {"opening": opening, "doors": doors_cells, "frame": frame_cells, "start": start, "mode": mode}


# --------------------------------------------------------------------------- non-rectangular massing helpers
def footprint_floor(g, offsets, ox: int, oz: int, y: int, material: str) -> int:
    """Fill a horizontal floor layer from footprint offsets (dx, dz) anchored at (ox, oz)."""
    n = 0
    for dx, dz in offsets:
        g.put(ox + dx, y, oz + dz, material)
        n += 1
    return n


def footprint_walls(g, offsets, ox: int, oz: int, y0: int, y1: int, material: str, *,
                    thickness: int = 1) -> list[tuple[int, int]]:
    """Extrude perimeter walls (thickness 1..n) from a footprint offset list.

    `offsets` from curves.l_shape_offsets / u_shape_offsets / t_shape_offsets /
    cross_offsets / octagon_offsets / disc_offsets. Returns the boundary offsets used.
    """
    if thickness < 1:
        raise ValueError("thickness must be >= 1")
    cells = set(offsets)
    boundary = set()
    for dx, dz in cells:
        if any((dx + ex, dz + ez) not in cells for ex, ez in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            boundary.add((dx, dz))
    layer = set(boundary)
    for _ in range(int(thickness) - 1):
        nxt = set()
        for dx, dz in cells - layer:
            if any((dx + ex, dz + ez) in layer for ex, ez in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                nxt.add((dx, dz))
        layer |= nxt
    y0, y1 = sorted((int(y0), int(y1)))
    for y in range(y0, y1 + 1):
        for dx, dz in layer:
            g.put(ox + dx, y, oz + dz, material)
    return sorted(layer)


def gable_roof(g, x0: int, x1: int, z0: int, z1: int, y0: int, material: str, *,
               ridge: str = "x", trim_material: str | None = None, overhang: int = 0) -> int:
    """Solid layered gable roof over a rectangular footprint.

    ridge='x': ridge runs along x (slopes toward north/south z); ridge='z': ridge along z.
    Each layer shrinks 1 block on both slope sides. `overhang` expands the base by that many
    blocks on all sides (remember to support the overhang). `trim_material` colors layer 0
    (eave/trim). Returns the number of roof layers.
    """
    if ridge not in ("x", "z"):
        raise ValueError("ridge must be 'x' or 'z'")
    x0, x1 = sorted((int(x0), int(x1)))
    z0, z1 = sorted((int(z0), int(z1)))
    oh = int(overhang)
    x0 -= oh; x1 += oh; z0 -= oh; z1 += oh
    layers = 0
    if ridge == "x":
        half = (z1 - z0) // 2
        for k in range(half + 1):
            zl, zr = z0 + k, z1 - k
            if zl > zr:
                break
            mat = trim_material if (trim_material and k == 0) else material
            g.fill(x0, x1, int(y0) + k, int(y0) + k, zl, zr, mat)
            layers += 1
    else:
        half = (x1 - x0) // 2
        for k in range(half + 1):
            xl, xr = x0 + k, x1 - k
            if xl > xr:
                break
            mat = trim_material if (trim_material and k == 0) else material
            g.fill(xl, xr, int(y0) + k, int(y0) + k, z0, z1, mat)
            layers += 1
    return layers


def hip_roof(g, x0: int, x1: int, z0: int, z1: int, y0: int, material: str, *,
             trim_material: str | None = None) -> int:
    """Solid layered hip/pyramid roof: each layer shrinks 1 block on all four sides."""
    x0, x1 = sorted((int(x0), int(x1)))
    z0, z1 = sorted((int(z0), int(z1)))
    k = 0
    while x0 + k <= x1 - k and z0 + k <= z1 - k:
        mat = trim_material if (trim_material and k == 0) else material
        g.fill(x0 + k, x1 - k, int(y0) + k, int(y0) + k, z0 + k, z1 - k, mat)
        k += 1
    return k


def stepped_terrace(g, x0: int, x1: int, z0: int, z1: int, y0: int, levels: int,
                    material: str, *, inset: int = 1, top_material: str | None = None) -> int:
    """Stacked/stepped terrace (退台): each level is one block higher and inset blocks smaller."""
    x0, x1 = sorted((int(x0), int(x1)))
    z0, z1 = sorted((int(z0), int(z1)))
    if levels < 1 or inset < 1:
        raise ValueError("levels and inset must be >= 1")
    built = 0
    for k in range(int(levels)):
        lx0, lx1 = x0 + inset * k, x1 - inset * k
        lz0, lz1 = z0 + inset * k, z1 - inset * k
        if lx0 > lx1 or lz0 > lz1:
            break
        mat = top_material if (top_material and k == levels - 1) else material
        g.fill(lx0, lx1, int(y0) + k, int(y0) + k, lz0, lz1, mat)
        built += 1
    return built


def bay_window(g, x: int, y0: int, z: int, side: str, width: int, depth: int, height: int,
               wall_material: str, glass_material: str = "glass") -> int:
    """Projecting bay window (凸窗) attached to a wall, making the facade non-flat.

    (x, z) is the centre cell of the wall opening; `side` is the outward direction
    ('north'=-Z, 'south'=+Z, 'west'=-X, 'east'=+X). The bay projects `depth` blocks
    outward, is `width` blocks wide along the wall and `height` blocks tall from y0
    (floor at y0-1, flat cap at y0+height). The wall cells at the opening are cleared so
    the bay opens into the room. Returns the number of bay cells written.
    """
    if side not in DIRECTIONS:
        raise ValueError("side must be north/south/east/west")
    if width < 1 or depth < 1 or height < 1:
        raise ValueError("width, depth, height must be >= 1")
    if side in ("east", "west"):
        ox, oz = (1 if side == "east" else -1), 0
        ax, az = 0, 1
    else:
        ox, oz = 0, (1 if side == "south" else -1)
        ax, az = 1, 0
    a0 = -(width // 2)
    a1 = a0 + width - 1
    n = 0
    # clear the wall opening so the bay connects to the interior
    for a in range(a0, a1 + 1):
        for yy in range(y0, y0 + height):
            g.put(x + ax * a, yy, z + az * a, "minecraft:air", skip_out_of_bounds=True)
    for d in range(1, depth + 1):
        for a in range(a0, a1 + 1):
            px, pz = x + ox * d + ax * a, z + oz * d + az * a
            # floor and cap
            g.put(px, y0 - 1, pz, wall_material, skip_out_of_bounds=True)
            g.put(px, y0 + height, pz, wall_material, skip_out_of_bounds=True)
            for yy in range(y0, y0 + height):
                if d == depth:
                    state = glass_material            # glazed front
                elif a in (a0, a1):
                    state = wall_material             # solid side cheeks
                else:
                    state = "minecraft:air"           # open interior
                g.put(px, yy, pz, state, skip_out_of_bounds=True)
                if state != "minecraft:air":
                    n += 1
    return n
