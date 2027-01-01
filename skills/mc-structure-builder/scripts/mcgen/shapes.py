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
    return (f"{b}[facing={facing},half={half},hinge={hinge},open={_bool(open)},"
            f"powered={_bool(powered)},waterlogged={_bool(waterlogged)}]")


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
    facing/hinge/open/powered/waterlogged. Returns the lower state."""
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
    """Place a two-block-tall plant: lower at y, upper at y+1."""
    b = _ns(base)
    name = b.rsplit(":", 1)[-1]
    if name not in TALL_PLANTS:
        raise ValueError(f"not a known two-block plant: {name}; known: {sorted(TALL_PLANTS)}")
    _check_in(g, x, y, z, "plant lower")
    _check_in(g, x, y + 1, z, "plant upper")
    g.put(x, y, z, f"{b}[half=lower,waterlogged={_bool(waterlogged)}]")
    g.put(x, y + 1, z, f"{b}[half=upper,waterlogged={_bool(waterlogged)}]")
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
      `landing_depth` cells forward and `width` cells across (so top step -> landing is 0.5);
    - `railings=True`: fence/wall/glass-pane style railing at y+1 on both open sides;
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
    for i in range(steps):
        sx, sy, sz = x + dx * i, y + i, z + dz * i
        for j in range(width):
            px, py, pz = sx + ax * j, sy, sz + az * j
            g.put(px, py, pz, state)
            stairs_cells.append((px, py, pz))
            if support and i > 0:
                g.put(px, sy - 1, pz, support)
            if clear_headroom:
                for cy in (sy + 1, sy + 2):
                    g.put(px, cy, pz, "minecraft:air", skip_out_of_bounds=True)
            if railings:
                for side in (-1, width):
                    rx, rz = px + ax * side, pz + az * side
                    g.put(rx, sy + 1, rz, railing_base, skip_out_of_bounds=True)
                    rail_cells.append((rx, sy + 1, rz))
    top_y = y + steps - 1
    top_x, top_z = x + dx * (steps - 1), z + dz * (steps - 1)
    if landing_depth and landing_depth > 0:
        lb = landing_base or support or base
        for d in range(1, landing_depth + 1):
            lx, lz = top_x + dx * d, top_z + dz * d
            for j in range(width):
                px, pz = lx + ax * j, lz + az * j
                g.put(px, top_y, pz, lb)
                landing_cells.append((px, top_y, pz))
                if clear_headroom:
                    for cy in (top_y + 1, top_y + 2):
                        g.put(px, cy, pz, "minecraft:air", skip_out_of_bounds=True)
                if railings:
                    for side in (-1, width):
                        rx, rz = px + ax * side, pz + az * side
                        g.put(rx, top_y + 1, rz, railing_base, skip_out_of_bounds=True)
                        rail_cells.append((rx, top_y + 1, rz))
    return {"stairs": stairs_cells, "landing": landing_cells, "railings": rail_cells}


def double_door(g, x: int, y: int, z: int, base: str, facing: str, *, axis: str = "x",
                count: int = 2, open: bool = False, powered: bool = False) -> list[str]:
    """Place a row of `count` doors (default 2 = grand double door) side by side.

    axis='x': doors at (x+i, y..y+1, z); axis='z': doors at (x, y..y+1, z+i).
    The wall opening must already be cleared to at least count x 2 cells.
    Hinges alternate left/right so a 2-wide pair reads as a proper double door.
    Returns the lower states.
    """
    if count < 1:
        raise ValueError("count must be >= 1")
    if axis not in ("x", "z"):
        raise ValueError("axis must be x or z")
    states = []
    for i in range(count):
        hinge = "left" if i % 2 == 0 else "right"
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
                   axis: str = "x", facing: str = "south", style: str = "round",
                   gate: str = "auto", door_base: str = "dark_oak", gate_base: str = "iron_bars",
                   frame_base: str | None = None, depth: int = 1, door_height: int = 2,
                   open_doors: bool = False) -> dict:
    """Build a centered, proportional grand entrance (arch + gate + optional frame).

    `center` is the geometric centre along the wall axis in block coordinates (block i spans
    [i, i+1)); for even widths pass an integer centre (e.g. 16.0), for odd widths a half-integer
    (e.g. 16.5). For axis='x' the wall runs along x at z=wall_coord; for axis='z' it runs along
    z at x=wall_coord.
    `gate`:
      * "doors": place `width` door panels filling the opening width (2-high; recommended for
        width 2-4, e.g. 2 = classic double door, 4 = wide four-panel gate);
      * "bars" / "portcullis": fill the lower `door_height` rows with gate_base (iron bars etc.);
      * "open": leave the arch as an open passage / porch;
      * "auto" (default): doors when width <= 4, otherwise open.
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
    start = int(round(center - width / 2.0))
    if axis == "x":
        opening = archway(g, start, y0, wall_coord, width, height, axis="x", depth=depth, style=style, fill=None)
    else:
        opening = archway(g, wall_coord, y0, start, width, height, axis="z", depth=depth, style=style, fill=None)
    mode = gate
    if mode == "auto":
        mode = "doors" if width <= 4 else "open"
    doors_cells = []
    if mode == "doors":
        if axis == "x":
            states = double_door(g, start, y0, wall_coord, door_base, facing, axis="x", count=width, open=open_doors)
        else:
            states = double_door(g, wall_coord, y0, start, door_base, facing, axis="z", count=width, open=open_doors)
        doors_cells = [s for s in states]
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
