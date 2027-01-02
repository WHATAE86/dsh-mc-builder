"""Original parametric building components and pure-data snapshot recipes.

All recipes are inert JSON data: no repository code is ever executed. Every
parameter is validated against a fixed whitelist and hard safety caps before a
voxel Grid is allocated.
"""
from __future__ import annotations

import io
import json
import math
import re
import tempfile
from pathlib import Path

from .grid import Grid, canonical_state, parse_state
from . import render

__all__ = [
    "validate", "build", "place", "preview", "extract", "dumps",
    "PARAM_SPECS", "CATEGORIES", "STATUSES", "MAX_DIM", "MAX_VOLUME",
    "MAX_SNAPSHOT_BLOCKS", "MAX_SNAPSHOT_STATES",
]

# ------------------------------------------------------------------ limits
MAX_DIM = 64                    # maximum size on any axis
MAX_VOLUME = 131072             # hard voxel allocation ceiling
MAX_SNAPSHOT_BLOCKS = 4096      # coordinate records in a snapshot recipe
MAX_SNAPSHOT_STATES = 64        # palette entries in a snapshot recipe
MAX_TEXT = 400

ID_RE = re.compile(r"^[a-z][a-z0-9._-]{0,63}$")
VERSION_RE = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,3}$")
STATE_BASE_RE = re.compile(r"^(?:minecraft:)?[a-z][a-z0-9_]{0,63}$")
PROP_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
PROP_VAL_RE = re.compile(r"^[a-z0-9_.-]{0,31}$")

FIELDS = frozenset({
    "id", "name", "version", "category", "tags", "description", "status",
    "minDataVersion", "maxDataVersion", "recipe",
})
CATEGORIES = frozenset({
    "stairs", "entrances", "roofs", "towers", "windows", "furniture",
    "lighting", "landscape", "buildings", "bridges", "walls", "decorations",
})
STATUSES = frozenset({"candidate", "verified", "featured", "retired"})

# Materials are restricted to states with known approximate preview colours.
STONE = ("stone_bricks", "polished_andesite", "deepslate_bricks", "bricks",
         "smooth_quartz", "calcite", "sandstone", "mossy_stone_bricks",
         "prismarine_bricks", "red_terracotta", "terracotta", "tuff_bricks")
WOOD = ("oak_planks", "spruce_planks", "dark_oak_planks", "mangrove_planks",
        "cherry_planks", "birch_planks", "CRIMSON_PLANKS".lower(), "bamboo_planks")
METAL = ("copper_block", "oxidized_copper", "exposed_copper", "gold_block",
         "iron_block", "netherite_block")
ACCENT = ("white_concrete", "black_concrete", "blue_concrete", "cyan_concrete",
          "red_concrete", "yellow_concrete", "green_concrete", "purple_concrete",
          "lapis_block", "quartz_block", "smooth_quartz", "gold_block")
GLASS = ("glass", "tinted_glass", "light_blue_stained_glass",
         "cyan_stained_glass", "white_stained_glass", "black_stained_glass")
LIGHT = ("lantern", "sea_lantern", "glowstone", "shroomlight",
         "soul_lantern", "copper_bulb", "redstone_lamp")
LEAVES = ("oak_leaves", "spruce_leaves", "cherry_leaves", "birch_leaves",
          "mangrove_leaves", "azalea_leaves")
MATERIALS = tuple(dict.fromkeys(STONE + WOOD + METAL + ACCENT + ("bookshelf", "moss_block")))
STAIR_BASES = {wood: wood.removesuffix('_planks') for wood in WOOD}
STAIR_BASES.update({stone: stone.removesuffix('s') for stone in STONE
                    if stone not in ('calcite', 'terracotta', 'red_terracotta')})


# ------------------------------------------------------------------ specs
def _int(lo: int, hi: int, default: int) -> dict:
    return {"type": "int", "min": lo, "max": hi, "default": default}


def _bool(default: bool) -> dict:
    return {"type": "bool", "default": default}


def _choice(choices, default: str) -> dict:
    return {"type": "choice", "choices": tuple(choices), "default": default}


PARAM_SPECS: dict[str, dict[str, dict]] = {
    "stairs": {
        # Each step rises exactly 1 block (Minecraft walkable), with an open
        # underside supported only by inclined side stringers.
        "steps": _int(2, 14, 8), "width": _int(2, 8, 3),
        "tread": _int(1, 3, 2),
        "material": _choice(STAIR_BASES, "oak_planks"),
        "rail_material": _choice(WOOD + METAL + STONE, "spruce_planks"),
        "rail": _bool(True), "landing": _bool(True),
        "stringer": _bool(True),
    },
    "arch_gate": {
        "width": _int(3, 11, 5), "height": _int(4, 12, 7),
        "depth": _int(1, 4, 2),
        "frame": _choice(STONE, "stone_bricks"),
        "accent": _choice(ACCENT + METAL, "smooth_quartz"),
        "open": _bool(True), "keystone": _bool(True),
    },
    "gable_roof": {
        "width": _int(5, 19, 9), "depth": _int(5, 19, 9),
        "pitch": _int(1, 4, 2), "eave": _int(0, 2, 1),
        "material": _choice(STONE + WOOD + METAL, "deepslate_bricks"),
        "trim": _choice(WOOD + METAL + ACCENT, "spruce_planks"),
        "dormer": _bool(True),
    },
    "watch_tower": {
        "size": _int(4, 10, 6), "height": _int(8, 24, 14),
        "material": _choice(STONE, "stone_bricks"),
        "roof_material": _choice(STONE + METAL, "oxidized_copper"),
        "balcony": _bool(True), "windows": _bool(True),
        "battlement": _bool(True),
    },
    "bay_window": {
        "width": _int(3, 9, 5), "height": _int(3, 8, 5),
        "projection": _int(1, 4, 2),
        "frame": _choice(WOOD + STONE, "dark_oak_planks"),
        "glass": _choice(GLASS, "cyan_stained_glass"),
        "mullions": _bool(True), "sill": _bool(True),
    },
    "study_desk": {
        "width": _int(3, 8, 5), "depth": _int(2, 5, 3),
        "height": _int(2, 4, 3),
        "wood": _choice(WOOD, "spruce_planks"),
        "accent": _choice(METAL + ACCENT, "oxidized_copper"),
        "drawers": _int(0, 3, 2), "lamp": _bool(True),
    },
    "lantern_post": {
        "height": _int(3, 10, 6), "arm": _int(0, 3, 2),
        "post_material": _choice(METAL + WOOD + STONE, "oxidized_copper"),
        "lamp_material": _choice(LIGHT, "lantern"),
        "double": _bool(False), "base": _bool(True),
    },
    "courtyard_tree": {
        "height": _int(4, 12, 8), "spread": _int(2, 6, 4),
        "trunk": _choice(WOOD, "oak_planks"),
        "leaves": _choice(LEAVES, "cherry_leaves"),
        "fruit": _bool(True), "planter": _bool(True),
    },
    "pavilion": {
        "width": _int(5, 13, 9), "depth": _int(5, 13, 9),
        "height": _int(4, 10, 6),
        "material": _choice(STONE, "calcite"),
        "roof_material": _choice(STONE + METAL + WOOD, "oxidized_copper"),
        "columns": _int(4, 8, 4), "open": _bool(True),
    },
    "footbridge": {
        "span": _int(5, 17, 9), "width": _int(3, 7, 4),
        "rise": _int(1, 4, 2),
        "material": _choice(STAIR_BASES, "stone_bricks"),
        "rail_material": _choice(WOOD + METAL + STONE, "oxidized_copper"),
        "posts": _bool(True),
    },
    "buttress_wall": {
        "length": _int(4, 16, 10), "height": _int(3, 10, 6),
        "thickness": _int(1, 3, 2),
        "material": _choice(STONE, "stone_bricks"),
        "trim": _choice(STONE + METAL, "smooth_quartz"),
        "buttresses": _int(0, 4, 3), "crenellation": _bool(True),
    },
    "altar_screen": {
        "width": _int(4, 12, 7), "height": _int(3, 8, 6),
        "depth": _int(1, 2, 1),
        "material": _choice(WOOD + STONE, "dark_oak_planks"),
        "inlay": _choice(ACCENT + METAL, "gold_block"),
        "pattern": _choice(("lattice", "sunburst", "wave"), "lattice"),
    },
    "snapshot": {"__data__": True},
}

for _kind, _spec in PARAM_SPECS.items():
    if _kind != 'snapshot':
        _spec['detailed'] = _bool(False)
KINDS = frozenset(PARAM_SPECS)


# ------------------------------------------------------------------ validation
def _check_state(state) -> str:
    if not isinstance(state, str) or not state or len(state) > 96:
        raise ValueError("invalid block state: must be a short string")
    base, props = parse_state(state)
    if not STATE_BASE_RE.match(base):
        raise ValueError(f"invalid block state base: {state!r}")
    if len(props) > 4:
        raise ValueError("too many block state properties")
    for k, v in props.items():
        if not PROP_KEY_RE.match(k) or not PROP_VAL_RE.match(v):
            raise ValueError(f"invalid block state property: {state!r}")
    return canonical_state(state)


def _safe_text(value, field: str, limit: int, *, nonempty: bool = True) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    if len(value) > limit or (nonempty and not value.strip()):
        raise ValueError(f"{field} length out of range")
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"{field} contains control characters")
    return value


def _validate_id(value, field: str = "id") -> str:
    if not isinstance(value, str) or not ID_RE.match(value) or ".." in value:
        raise ValueError(f"{field} must match [a-z][a-z0-9._-]{{0,63}} without '..'")
    return value


def validate_params(kind: str, params) -> dict:
    """Validate and fill defaults for a recipe's params; never executes code."""
    if kind not in PARAM_SPECS:
        raise ValueError(f"unsupported recipe kind: {kind!r}")
    if not isinstance(params, dict):
        raise ValueError("recipe.params must be an object")
    specs = PARAM_SPECS[kind]
    if specs.get("__data__"):
        return _validate_snapshot_params(params)
    unknown = set(params) - set(specs)
    if unknown:
        raise ValueError(f"unknown parameters for {kind}: {sorted(unknown)}")
    out = {}
    for key, spec in specs.items():
        value = params.get(key, spec["default"])
        if spec["type"] == "int":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{kind}.{key} must be an integer")
            if not spec["min"] <= value <= spec["max"]:
                raise ValueError(f"{kind}.{key} must be in [{spec['min']},{spec['max']}]")
        elif spec["type"] == "bool":
            if not isinstance(value, bool):
                raise ValueError(f"{kind}.{key} must be a boolean")
        else:
            if not isinstance(value, str) or value not in spec["choices"]:
                raise ValueError(f"{kind}.{key} must be one of {spec['choices']}")
        out[key] = value
    return out


def _validate_snapshot_params(params) -> dict:
    allowed = {"size", "palette", "blocks"}
    unknown = set(params) - allowed
    if unknown:
        raise ValueError(f"unknown snapshot parameters: {sorted(unknown)}")
    size = params.get("size")
    if (not isinstance(size, list) or len(size) != 3
            or any(isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_DIM
                   for v in size)):
        raise ValueError(f"snapshot.size must be 3 integers in [1,{MAX_DIM}]")
    if size[0] * size[1] * size[2] > MAX_VOLUME:
        raise ValueError("snapshot volume exceeds safety cap")
    palette = params.get("palette")
    if (not isinstance(palette, list) or not 1 <= len(palette) <= MAX_SNAPSHOT_STATES):
        raise ValueError(f"snapshot.palette must have 1..{MAX_SNAPSHOT_STATES} states")
    norm_palette = ["minecraft:air"]
    for state in palette:
        cs = _check_state(state)
        if cs not in norm_palette:
            norm_palette.append(cs)
    blocks = params.get("blocks")
    if not isinstance(blocks, list) or len(blocks) > MAX_SNAPSHOT_BLOCKS:
        raise ValueError(f"snapshot.blocks must be a list of at most {MAX_SNAPSHOT_BLOCKS} entries")
    norm_blocks = []
    seen = set()
    for entry in blocks:
        if (not isinstance(entry, list) or len(entry) != 4
                or any(isinstance(v, bool) or not isinstance(v, int) for v in entry[:3])
                or isinstance(entry[3], bool) or not isinstance(entry[3], int)):
            raise ValueError("snapshot block entry must be [x,y,z,palette_index]")
        x, y, z, idx = entry
        if not (0 <= x < size[0] and 0 <= y < size[1] and 0 <= z < size[2]):
            raise ValueError("snapshot block coordinate out of bounds")
        if not 0 <= idx < len(norm_palette) or idx == 0:
            raise ValueError("snapshot palette index out of range")
        key = (x, y, z)
        if key in seen:
            raise ValueError("duplicate snapshot coordinate")
        seen.add(key)
        norm_blocks.append([x, y, z, idx])
    return {"size": list(size), "palette": norm_palette, "blocks": norm_blocks}


def validate(component) -> None:
    """Validate a component dict against the public schema and safety caps."""
    if not isinstance(component, dict):
        raise ValueError("component must be an object")
    missing = FIELDS - set(component)
    if missing:
        raise ValueError(f"component missing fields: {sorted(missing)}")
    extra = set(component) - FIELDS
    if extra:
        raise ValueError(f"component has disallowed fields: {sorted(extra)}")
    _validate_id(component["id"])
    _safe_text(component["name"], "name", 80)
    version = component["version"]
    if not isinstance(version, str) or not VERSION_RE.match(version):
        raise ValueError("version must be MAJOR.MINOR.PATCH")
    if component["category"] not in CATEGORIES:
        raise ValueError(f"invalid category: {component['category']!r}")
    if component["status"] not in STATUSES:
        raise ValueError(f"invalid status: {component['status']!r}")
    tags = component["tags"]
    if (not isinstance(tags, list) or len(tags) > 12
            or any(not isinstance(t, str) or not 1 <= len(t) <= 32
                   or any(ord(c) < 32 for c in t) for t in tags)):
        raise ValueError("tags must be at most 12 short strings")
    _safe_text(component["description"], "description", MAX_TEXT, nonempty=False)
    lo, hi = component["minDataVersion"], component["maxDataVersion"]
    for v in (lo, hi):
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 99999:
            raise ValueError("data versions must be integers in [1,99999]")
    if lo > hi:
        raise ValueError("minDataVersion must not exceed maxDataVersion")
    recipe = component["recipe"]
    if not isinstance(recipe, dict) or set(recipe) != {"kind", "params"}:
        raise ValueError("recipe must contain exactly 'kind' and 'params'")
    if not isinstance(recipe["kind"], str):
        raise ValueError("recipe.kind must be a string")
    validate_params(recipe["kind"], recipe["params"])


def dumps(component) -> bytes:
    """Deterministic UTF-8 JSON bytes for a validated component."""
    validate(component)
    return json.dumps(component, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


# ------------------------------------------------------------------ helpers
def _s(name: str) -> str:
    return name if ":" in name else "minecraft:" + name


def _fill(g, x0, x1, y0, y1, z0, z1, state):
    g.fill(x0, x1, y0, y1, z0, z1, _s(state), clip=True)


def _put(g, x, y, z, state):
    g.put(x, y, z, _s(state), skip_out_of_bounds=True)


def _ground_filter(g: Grid) -> None:
    """Drop any voxel not face-connected to the y=0 ground layer."""
    import numpy as np
    coords = set(zip(*np.nonzero(g.blocks)))  # (y, x, z)
    ground = {c for c in coords if c[0] == 0}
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
    for y, x, z in coords - seen:
        g.blocks[y, x, z] = 0


def _finalize(g: Grid) -> Grid:
    """Anchor the occupied bounding box at (0,0,0) and enforce size caps."""
    bb = g.bbox()
    if bb is None:
        raise ValueError("generated component is empty")
    (x0, y0, z0), (x1, y1, z1) = bb["min"], bb["max"]
    sx, sy, sz = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    if max(sx, sy, sz) > MAX_DIM or sx * sy * sz > MAX_VOLUME:
        raise ValueError("generated component exceeds safety caps")
    out = Grid(sx, sy, sz)
    out.palette = list(g.palette)
    out._index = dict(g._index)
    out.blocks = g.blocks[y0:y1 + 1, x0:x1 + 1, z0:z1 + 1].copy()
    return out


# ------------------------------------------------------------------ generators
def _gen_stairs(p) -> Grid:
    """Open-riser flight: single-layer 1-block treads on inclined side stringers.

    No solid wedge under the treads; the clear walkable corridor `x=ox..ox+w-1`
    stays free of rails and posts, and every rail/post connects face-to-face
    down to the stringer or ground.
    """
    steps, w, tread = p["steps"], p["width"], p["tread"]
    rail, stringer, landing = p["rail"], p["stringer"], p["landing"]
    g = Grid(w + 4, steps + 5, steps * tread + (3 if landing else 0) + 3)
    ox, oz = 2, 1
    mat, rm = _s(p["material"]), _s(p["rail_material"])
    nose = STAIR_BASES[p['material']] + '_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]'
    sides = (ox - 1, ox + w)
    for i in range(steps):
        y = i                                   # 1-block rise per tread: walkable
        z0, z1 = oz + i * tread, oz + (i + 1) * tread - 1
        _fill(g, ox, ox + w - 1, y, y, z0, z1, mat)
        if stringer and i > 0:
            # Under-tread cleats carry the tread ends; the middle stays open air.
            for x in (ox, ox + w - 1):
                sy = max(0, i - 1)
                _fill(g, x, x, sy, sy, z0, z1, rm)
        # Rise towards +Z in two half-blocks; no jumping over a full block.
        _fill(g, ox, ox + w - 1, y, y, z0, z0, nose)
        for x in sides:
            if stringer:
                sy = max(0, i - 1)              # inclined beam below the tread
                _fill(g, x, x, sy, sy, z0, z1, rm)
                if i >= 2:                      # face-connect beam steps at riser
                    _put(g, x, i - 2, z0, rm)
            else:
                _fill(g, x, x, 0, y, z0, z0, rm)  # grounded side post supports tread
            if rail:
                ry = y + 2                      # handrail, outside clear width
                _fill(g, x, x, ry, ry, z0, z1, rm)
                if i < steps - 1:
                    _put(g, x, ry + 1, z1, rm)  # face-connect inclined handrail
                if i % 3 == 0:
                    py = max(0, i - 1) if stringer else 0
                    _fill(g, x, x, py, ry, z0, z0, rm)  # grounded newel post
    if landing:
        lz = oz + steps * tread
        top = steps - 1
        _fill(g, ox, ox + w - 1, top, top, lz, lz + 1, mat)
        for x in sides:
            post_top = top + 2 if rail else top
            _fill(g, x, x, 0, post_top, lz, lz + 1, rm)  # grounded landing posts
            if rail:
                _fill(g, x, x, top + 2, top + 2, lz, lz + 1, rm)
    return g


def _gen_arch_gate(p) -> Grid:
    w, h, d = p["width"], p["height"], p["depth"]
    g = Grid(w + 4, h + 4, d + 4)
    ox, oz = 2, 2
    frame, accent = _s(p["frame"]), _s(p["accent"])
    _fill(g, ox - 1, ox + w, 0, h + 1, oz - 1, oz + d, frame)
    _fill(g, ox - 1, ox + w, 0, 0, oz - 1, oz + d, accent)
    cx = ox + (w - 1) / 2.0
    half_open = max(1.0, (w - 2) / 2.0)
    arch_rise = min(3, max(1, h // 3))
    ring = {}
    for x in range(ox, ox + w):
        u = min(1.0, abs(x - cx) / half_open)
        top = h - 1 - int(round((1.0 - math.sqrt(max(0.0, 1.0 - u * u))) * arch_rise))
        top = max(1, top)
        ring[x] = top
        _fill(g, x, x, 1, top, oz - 1, oz + d, "minecraft:air")
        if p["keystone"]:
            _put(g, x, top + 1, oz - 1, accent)
            _put(g, x, top + 1, oz + d, accent)
    if not p["open"]:
        from .shapes import double_door
        mid = oz + d // 2
        for x in range(ox, ox + w):
            _fill(g, x, x, 1, ring[x], mid, mid, 'dark_oak_planks' if ring[x] <= 3 else 'tinted_glass')
        _fill(g, ox, ox + w - 1, 3, 3, mid, mid, accent)
        double_door(g, ox + (w-2)//2, 1, mid, 'dark_oak', 'north')
    if p["keystone"]:
        kx = int(round(cx))
        _fill(g, kx, kx, h + 1, h + 2, oz - 1, oz + d, accent)
    return g


def _gen_gable_roof(p) -> Grid:
    w, d, pitch, eave = p["width"], p["depth"], p["pitch"], p["eave"]
    half = w // 2
    g = Grid(w + 2 * eave + 4, half * pitch + 5, d + 2 * eave + 4)
    ox, oz = eave + 2, eave + 2
    mat, trim = _s(p["material"]), _s(p["trim"])
    for level in range(half + 1):
        x0, x1 = ox + level, ox + w - 1 - level
        y0, y1 = level * pitch, level * pitch + pitch - 1
        if x0 > x1:
            break
        _fill(g, x0, x1, y0, y1, oz, oz + d - 1, mat)
        # gable bargeboards on both ends
        _fill(g, x0, x0, y0, y1, oz - 1, oz - 1, trim)
        _fill(g, x0, x0, y0, y1, oz + d, oz + d, trim)
        _fill(g, x1, x1, y0, y1, oz - 1, oz - 1, trim)
        _fill(g, x1, x1, y0, y1, oz + d, oz + d, trim)
    # eave cornice
    _fill(g, ox - 1, ox + w, 0, 0, oz - 1, oz + d, trim)
    # ridge cap
    ry = half * pitch + pitch - 1
    _fill(g, ox + half, ox + half, ry, ry, oz - 1, oz + d, trim)
    if p["dormer"] and w >= 7 and d >= 7:
        dx = ox + w // 2
        _fill(g, dx - 1, dx + 1, 1, pitch + 2, oz - 2, oz + 1, trim)
        _fill(g, dx - 1, dx - 1, 1, pitch + 1, oz - 2, oz - 2, mat)
        _fill(g, dx + 1, dx + 1, 1, pitch + 1, oz - 2, oz - 2, mat)
        _fill(g, dx, dx, 2, pitch + 1, oz - 2, oz - 2, "light_blue_stained_glass")
        _put(g, dx, pitch + 3, oz - 2, mat)
        _put(g, dx, pitch + 3, oz - 1, mat)
    return g


def _gen_watch_tower(p) -> Grid:
    s, h = p["size"], p["height"]
    g = Grid(s + 6, h + 8, s + 6)
    ox, oz = 3, 3
    mat, roof = _s(p["material"]), _s(p["roof_material"])
    _fill(g, ox - 1, ox + s, 0, 0, oz - 1, oz + s, mat)
    for y in range(h):
        _fill(g, ox, ox + s - 1, y, y, oz, oz, mat)
        _fill(g, ox, ox + s - 1, y, y, oz + s - 1, oz + s - 1, mat)
        _fill(g, ox, ox, y, y, oz, oz + s - 1, mat)
        _fill(g, ox + s - 1, ox + s - 1, y, y, oz, oz + s - 1, mat)
        if y > 0 and y % 6 == 0:
            _fill(g, ox + 1, ox + s - 2, y, y, oz + 1, oz + s - 2, mat)
    # corner buttresses tapering upward
    for y in range(0, h // 2 + 2):
        if y < h // 4:
            pts = [(ox - 1, oz - 1), (ox + s, oz - 1), (ox - 1, oz + s), (ox + s, oz + s)]
        else:
            pts = [(ox - 1, oz), (ox + s, oz), (ox, oz - 1), (ox + s - 1, oz + s)]
        for x, z in pts:
            _put(g, x, y, z, mat)
    if p["windows"]:
        for y in (h // 3, (2 * h) // 3):
            if y + 2 < h - 2:
                _fill(g, ox + s // 2, ox + s // 2, y, y + 2, oz, oz, "glass")
                _fill(g, ox + s // 2, ox + s // 2, y, y + 2, oz + s - 1, oz + s - 1, "glass")
                _fill(g, ox, ox, y, y + 2, oz + s // 2, oz + s // 2, "glass")
                _fill(g, ox + s - 1, ox + s - 1, y, y + 2, oz + s // 2, oz + s // 2, "glass")
    # corbelled crown
    _fill(g, ox - 1, ox + s, h, h, oz - 1, oz + s, mat)
    _fill(g, ox - 1, ox + s, h + 1, h + 1, oz - 1, oz + s, roof)
    if p["battlement"]:
        for x in range(ox - 1, ox + s + 1):
            if (x - ox) % 2 == 0:
                _put(g, x, h + 2, oz - 1, roof)
                _put(g, x, h + 2, oz + s, roof)
        for z in range(oz - 1, oz + s + 1):
            if (z - oz) % 2 == 0:
                _put(g, ox - 1, h + 2, z, roof)
                _put(g, ox + s, h + 2, z, roof)
    else:
        for level in range(1, s // 2 + 2):
            _fill(g, ox - 1 + level, ox + s - level, h + 1 + level, h + 1 + level,
                  oz - 1 + level, oz + s - level, roof)
    if p["balcony"] and h >= 10:
        by = max(2, h - 5)
        _fill(g, ox + s, ox + s + 2, by, by, oz, oz + s - 1, "spruce_planks")
        # corbel brackets attach the cantilever to the tower wall (no floating deck)
        for z in (oz, oz + s - 1):
            _put(g, ox + s + 1, by - 1, z, "spruce_planks")
            _put(g, ox + s, by - 2, z, mat)
        _fill(g, ox + s + 2, ox + s + 2, by + 1, by + 1, oz, oz + s - 1, "spruce_fence")
        _fill(g, ox + s, ox + s + 2, by + 1, by + 1, oz, oz, "spruce_fence")
        _fill(g, ox + s, ox + s + 2, by + 1, by + 1, oz + s - 1, oz + s - 1, "spruce_fence")
    return g


def _gen_bay_window(p) -> Grid:
    w, h, proj = p["width"], p["height"], p["projection"]
    g = Grid(w + 4, h + 5, proj + 5)
    ox, oz = 2, 1
    frame, glass = _s(p["frame"]), _s(p["glass"])
    # wall plane surrounds the opening
    _fill(g, ox - 1, ox + w, 0, h + 1, oz, oz, frame)
    _fill(g, ox, ox + w - 1, 1, h, oz, oz, "minecraft:air")
    # glazed bay box; continuous side jambs tie the projection to the wall
    _fill(g, ox, ox + w - 1, 1, h, oz + proj, oz + proj, glass)
    _fill(g, ox + 1, ox + w - 2, 1, h, oz + 1, oz + proj - 1, "minecraft:air")
    for x in (ox, ox + w - 1):
        _fill(g, x, x, 1, h, oz, oz + proj, frame)
    _fill(g, ox, ox + w - 1, h, h, oz + proj, oz + proj, frame)
    _fill(g, ox, ox + w - 1, 1, 1, oz + proj, oz + proj, frame)
    if p["mullions"]:
        mid = ox + w // 2
        _fill(g, mid, mid, 1, h, oz + proj, oz + proj, frame)
        _fill(g, ox, ox + w - 1, h // 2 + 1, h // 2 + 1, oz + proj, oz + proj, frame)
    if p["sill"]:
        _fill(g, ox - 1, ox + w, 0, 0, oz + 1, oz + proj + 1, frame)
        _fill(g, ox - 1, ox + w, h + 1, h + 1, oz + proj, oz + proj, frame)
        _fill(g, ox, ox + w - 1, h + 2, h + 2, oz + proj - 1, oz + proj, frame)
    return g


def _gen_study_desk(p) -> Grid:
    w, d, h = p["width"], p["depth"], p["height"]
    g = Grid(w + 2, h + 6, d + 4)
    ox, oz = 1, 1
    wood, accent = _s(p["wood"]), _s(p["accent"])
    _fill(g, ox, ox + w - 1, h, h, oz, oz + d - 1, wood)
    for x in (ox, ox + w - 1):
        for z in (oz, oz + d - 1):
            _fill(g, x, x, 0, h - 1, z, z, wood)
    _fill(g, ox + 1, ox + w - 2, 1, 1, oz + 1, oz + d - 2, wood)
    # hutch back with shelving and books
    _fill(g, ox, ox + w - 1, h + 1, h + 3, oz + d - 1, oz + d - 1, wood)
    _fill(g, ox + 1, ox + w - 2, h + 2, h + 2, oz + d - 1, oz + d - 1, "minecraft:air")
    _fill(g, ox + 1, ox + w - 2, h + 1, h + 1, oz + d - 2, oz + d - 2, wood)
    for i in range(min(w - 2, 4)):
        _put(g, ox + 1 + i, h + 1, oz + d - 2, accent if i % 2 else "bookshelf")
    # grounded drawer pedestal with accent pulls on the front face
    if p["drawers"] > 0 and d >= 3:
        _fill(g, ox + 1, ox + 2, 0, h - 1, oz + 1, oz + d - 2, wood)
        for j in range(min(p["drawers"], h - 1)):
            _put(g, ox + 1, h - 1 - j, oz, accent)
    if p["lamp"]:
        lx = ox + w - 1
        _fill(g, lx, lx, h + 1, h + 2, oz, oz, accent)
        _put(g, lx, h + 3, oz, "copper_bulb[lit=true,powered=false]")
    # inkwell and open book resting on the tabletop
    _put(g, ox + w - 2, h + 1, oz + 1, "black_concrete")
    _fill(g, ox + 1, ox + min(w - 2, 2), h + 1, h + 1, oz + 1, oz + 1, "white_concrete")
    return g


def _gen_lantern_post(p) -> Grid:
    h, arm = p["height"], p["arm"]
    g = Grid(2 * arm + 5, h + 4, 5)
    cx, cz = arm + 2, 2
    post, lamp = _s(p["post_material"]), _s(p["lamp_material"])
    if p['lamp_material'] in ('lantern', 'soul_lantern'):
        lamp += '[hanging=true,waterlogged=false]'
    if p["base"]:
        _fill(g, cx - 1, cx + 1, 0, 0, cz - 1, cz + 1, post)
        _put(g, cx, 1, cz, post)
    _fill(g, cx, cx, 0, h, cz, cz, post)
    _fill(g, cx, cx, h + 1, h + 2, cz, cz, post)
    ends = [cx + arm] if arm > 0 else []
    if p["double"] and arm > 0:
        ends.append(cx - arm)
    for end in ends:
        step = 1 if end > cx else -1
        for x in range(cx, end + step, step):
            _put(g, x, h, cz, post)
        _put(g, end, h - 1, cz, lamp)
        _put(g, end, h + 1, cz, post)
    if arm == 0:
        _fill(g, cx, cx, h + 2, h + 2, cz - 1, cz + 1, post)
        _put(g, cx, h + 1, cz + 1, lamp)
        _put(g, cx, h + 1, cz - 1, lamp)
    return g


def _gen_courtyard_tree(p) -> Grid:
    h, spread = p["height"], p["spread"]
    g = Grid(2 * spread + 5, h + 5, 2 * spread + 5)
    c = spread + 2
    trunk, leaves = _s(p["trunk"]), _s(p["leaves"]) + '[distance=7,persistent=true,waterlogged=false]'
    base = 1 if p["planter"] else 0
    if p["planter"]:
        r = spread + 1
        for x in range(c - r, c + r + 1):
            for z in range(c - r, c + r + 1):
                edge = max(abs(x - c), abs(z - c)) >= r
                _put(g, x, 0, z, "stone_bricks" if edge else "coarse_dirt")
                if edge:
                    _put(g, x, 1, z, "smooth_quartz")
    _fill(g, c, c, base, base + h - 3, c, c, trunk)  # rests on soil or ground
    # root flare and boughs
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        _put(g, c + dx, base, c + dz, trunk)
    for by in (base + h - 4, base + h - 5):
        if by > base:
            for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if abs(dx) + abs(dz) <= spread:
                    _put(g, c + dx, by, c + dz, trunk)
    # layered organic canopy with deterministic dither
    rmax = min(spread, 5)
    for dy in range(-1, 4):
        radius = max(1, rmax - abs(dy - 1))
        y = base + h - 3 + dy
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                dist = math.hypot(dx, dz)
                if dist > radius + 0.35:
                    continue
                if dist > radius - 0.5 and (dx * 7 + dz * 11 + dy * 5) % 4 == 0:
                    continue
                _put(g, c + dx, y, c + dz, leaves)
                if p["fruit"] and (dx * 13 + dz * 5 + dy * 17) % 19 == 0 and dy >= 0:
                    _put(g, c + dx, y, c + dz, "red_concrete")
    _put(g, c, base + h + 1, c, leaves)
    _ground_filter(g)  # edge dithering can leave isolated diagonal leaf clusters
    return g


def _gen_pavilion(p) -> Grid:
    w, d, h = p["width"], p["depth"], p["height"]
    g = Grid(w + 4, h + 7, d + 4)
    ox, oz = 2, 2
    mat, roof = _s(p["material"]), _s(p["roof_material"])
    _fill(g, ox - 1, ox + w, 0, 0, oz - 1, oz + d, mat)
    _fill(g, ox, ox + w - 1, 0, 0, oz, oz + d - 1, "smooth_quartz")
    corners = [(ox, oz), (ox + w - 1, oz), (ox, oz + d - 1), (ox + w - 1, oz + d - 1)]
    cols = list(corners)
    if p["columns"] >= 6:
        cols += [(ox + w // 2, oz), (ox + w // 2, oz + d - 1)]
    if p["columns"] >= 8:
        cols += [(ox, oz + d // 2), (ox + w - 1, oz + d // 2)]
    for x, z in cols[:p["columns"]]:
        _fill(g, x, x, 1, h - 1, z, z, mat)
        _put(g, x, 1, z, "smooth_quartz")
        _put(g, x, h - 1, z, "smooth_quartz")
    if not p["open"]:
        _fill(g, ox + 1, ox + w - 2, 1, h - 1, oz + d - 1, oz + d - 1, "white_stained_glass")
        _fill(g, ox + w // 2, ox + w // 2, 1, h - 1, oz + d - 1, oz + d - 1, mat)
    _fill(g, ox - 1, ox + w, h, h, oz - 1, oz + d, roof)
    tiers = min(4, (min(w, d) + 1) // 2)
    for level in range(1, tiers + 1):
        _fill(g, ox - 1 + level, ox + w - level, h + level, h + level,
              oz - 1 + level, oz + d - level, roof)
        if level < tiers:
            _put(g, ox - 1 + level, h + level + 1, oz - 1 + level, roof)
            _put(g, ox + w - level, h + level + 1, oz - 1 + level, roof)
            _put(g, ox - 1 + level, h + level + 1, oz + d - level, roof)
            _put(g, ox + w - level, h + level + 1, oz + d - level, roof)
    _put(g, ox + w // 2, h - 1, oz + d // 2, "lantern[hanging=true,waterlogged=false]")
    _put(g, ox + w // 2, h, oz + d // 2, "dark_oak_planks")
    return g


def _gen_footbridge(p) -> Grid:
    span, w, rise = p["span"], p["width"], p["rise"]
    g = Grid(span + 4, rise + 6, w + 4)
    ox, oz = 2, 2
    mat, rail = _s(p["material"]), _s(p["rail_material"])
    center = (span - 1) / 2.0
    rise = min(rise, (span - 2) // 2)
    heights = [min(x, span - 1 - x, round(rise * (1 - ((x-center)/center)**2))) for x in range(span)]
    if span % 2: heights[span//2] = heights[span//2 - 1]
    for x in range(span):
        y = heights[x]
        _fill(g, ox + x, ox + x, max(0,y-1), y, oz, oz + w - 1, mat)
        outer = x - 1 if x < center else x + 1
        if 0 <= outer < span and heights[outer] < y:
            face = 'east' if x < center else 'west'
            step = STAIR_BASES[p['material']] + f'_stairs[facing={face},half=bottom,shape=straight,waterlogged=false]'
            _fill(g, ox + x, ox + x, y, y, oz, oz + w - 1, step)
        for z in (oz - 1, oz + w):
            _put(g, ox + x, y, z, rail)          # curb attached to deck edge
            _put(g, ox + x, y + 1, z, rail)      # parapet rests on the curb
            if p["posts"] and x % 3 == 0:
                _put(g, ox + x, y + 2, z, rail)
    for z in (oz - 1, oz + w):
        _fill(g, ox - 1, ox - 1, 0, 2, z, z, mat)
        _fill(g, ox + span, ox + span, 0, 2, z, z, mat)
    return g


def _gen_buttress_wall(p) -> Grid:
    length, h, thick = p["length"], p["height"], p["thickness"]
    g = Grid(length + 4, h + 5, thick + 6)
    ox, oz = 2, 3
    mat, trim = _s(p["material"]), _s(p["trim"])
    _fill(g, ox, ox + length - 1, 0, h - 1, oz, oz + thick - 1, mat)
    _fill(g, ox, ox + length - 1, h // 2, h // 2, oz, oz + thick - 1, trim)
    _fill(g, ox, ox + length - 1, h, h, oz - 1, oz + thick, trim)
    n = p["buttresses"]
    for i in range(n):
        bx = ox + int(round((i + 0.5) * length / max(1, n)))
        bx = min(ox + length - 1, max(ox, bx))
        top = min(h - 1, max(2, int(h * 0.75)))
        _fill(g, bx, bx, 0, top, oz - 2, oz + thick + 1, mat)
        _fill(g, bx, bx, top, top, oz - 2, oz + thick + 1, trim)
        # arrow slit above the buttress
        if top + 2 < h:
            _fill(g, bx, bx, top + 1, min(h - 1, top + 2), oz, oz + thick - 1,
                  "minecraft:air")
    if p["crenellation"]:
        for x in range(ox, ox + length, 2):
            _put(g, x, h + 1, oz, trim)
            _put(g, x, h + 1, oz + thick - 1, trim)
    return g


def _gen_altar_screen(p) -> Grid:
    w, h, d = p["width"], p["height"], p["depth"]
    g = Grid(w + 4, h + 4, d + 4)
    ox, oz = 2, 2
    mat, inlay = _s(p["material"]), _s(p["inlay"])
    _fill(g, ox - 1, ox + w, 0, 1, oz, oz + d - 1, mat)
    _fill(g, ox - 1, ox - 1, 0, h + 1, oz, oz + d - 1, mat)
    _fill(g, ox + w, ox + w, 0, h + 1, oz, oz + d - 1, mat)
    _fill(g, ox - 1, ox + w, h + 1, h + 1, oz, oz + d - 1, mat)
    _fill(g, ox - 1, ox + w, h + 2, h + 2, oz, oz + d - 1, inlay)
    cx, cy = (w - 1) / 2.0, (h - 2) / 2.0
    active = set()
    for u in range(w):
        for v in range(h - 1):
            if p["pattern"] == "lattice":
                hit = (u + v) % 3 == 0 or (u - v) % 3 == 0
            elif p["pattern"] == "sunburst":
                dist = math.hypot(u - cx, v - cy)
                hit = (int(round(dist)) % 2 == 0) or (u == int(cx)) or (v == int(cy))
            else:
                hit = abs(v - (h - 3) / 2.0 - 1.4 * math.sin(u * 0.9)) < 0.75
            if hit:
                active.add((u, v))
    # Keep only fretwork face-connected to the frame/plinth: no floating inlay.
    reachable = set()
    stack = [c for c in active if c[0] in (0, w - 1) or c[1] in (0, h - 2)]
    while stack:
        cell = stack.pop()
        if cell in reachable:
            continue
        reachable.add(cell)
        for du, dv in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cell[0] + du, cell[1] + dv)
            if nxt in active and nxt not in reachable:
                stack.append(nxt)
    for u, v in reachable:
        _fill(g, ox + u, ox + u, v + 2, v + 2, oz, oz + d - 1, inlay)
    return g


GENERATORS = {
    "stairs": _gen_stairs, "arch_gate": _gen_arch_gate,
    "gable_roof": _gen_gable_roof, "watch_tower": _gen_watch_tower,
    "bay_window": _gen_bay_window, "study_desk": _gen_study_desk,
    "lantern_post": _gen_lantern_post, "courtyard_tree": _gen_courtyard_tree,
    "pavilion": _gen_pavilion, "footbridge": _gen_footbridge,
    "buttress_wall": _gen_buttress_wall, "altar_screen": _gen_altar_screen,
}


def _gen_snapshot(p) -> Grid:
    sx, sy, sz = p["size"]
    g = Grid(sx, sy, sz, palette=p["palette"])
    for x, y, z, idx in p["blocks"]:
        g.blocks[y, x, z] = idx
    return g


# ------------------------------------------------------------------ public API
def build(component, **overrides) -> Grid:
    """Build a normalized local-origin Grid from a validated component."""
    validate(component)
    recipe = component["recipe"]
    kind = recipe["kind"]
    params = validate_params(kind, recipe["params"])
    if overrides:
        unknown = set(overrides) - set(PARAM_SPECS[kind]) if kind != "snapshot" else set(overrides)
        if unknown:
            raise ValueError(f"unknown build overrides: {sorted(unknown)}")
        params = validate_params(kind, {**params, **overrides})
    gen = _gen_snapshot if kind == "snapshot" else GENERATORS[kind]
    grid = gen(params)
    grid = _finalize(grid)
    if params.get('detailed'):
        from .meridian_detail import refine
        grid = refine(kind, params, grid)
    return grid


def place(g: Grid, component, position=(0, 0, 0), **overrides) -> dict:
    """Place a component into `g`; refuse out-of-bounds without partial writes."""
    if not isinstance(g, Grid):
        raise TypeError("target must be a Grid")
    if (not isinstance(position, (tuple, list)) or len(position) != 3
            or any(isinstance(v, bool) or not isinstance(v, int) for v in position)):
        raise ValueError("position must be a 3-tuple of integers")
    x, y, z = (int(v) for v in position)
    local = build(component, **overrides)
    size = [local.X, local.Y, local.Z]
    if x < 0 or y < 0 or z < 0 or x + local.X > g.X or y + local.Y > g.Y or z + local.Z > g.Z:
        return {"ok": False, "placed": 0, "overwritten": 0,
                "position": [x, y, z], "size": size,
                "message": "out_of_bounds"}
    occupied = local.blocks != 0
    ys, xs, zs = np_nonzero(occupied)
    overwritten = 0
    for ly, lx, lz in zip(ys, xs, zs):
        tx, ty, tz = x + int(lx), y + int(ly), z + int(lz)
        if g.blocks[ty, tx, tz] != 0:
            overwritten += 1
        g.put(tx, ty, tz, local.palette[int(local.blocks[ly, lx, lz])])
    return {"ok": True, "placed": len(ys), "overwritten": overwritten,
            "position": [x, y, z], "size": size, "message": "placed"}


def np_nonzero(arr):
    import numpy as np
    return np.nonzero(arr)


# Camera azimuths chosen so each component's characteristic front is visible.
_FRONT_NEG_Z = frozenset({
    "stairs", "arch_gate", "gable_roof", "bay_window", "study_desk",
})


def _preview_png(component, width: int = 320, height: int = 240) -> bytes:
    grid = build(component)
    span = max(grid.X, grid.Y, grid.Z)
    cx, cy, cz = grid.X / 2.0, grid.Y / 2.0, grid.Z / 2.0
    dist = span * 1.05 + 4.0
    kind = component["recipe"]["kind"]
    az = -1.18 if kind in _FRONT_NEG_Z else 1.18
    elev = 0.82 if kind == "snapshot" else 0.64
    eye = (cx + dist * 0.46, cy + dist * elev, cz + dist * az)
    target = (cx, cy, cz)
    with tempfile.TemporaryDirectory(prefix="mcgen-preview-") as tmp:
        out = Path(tmp) / "preview.png"
        render.render_perspective(
            grid, str(out), eye=eye, target=target, fov=50.0,
            width=width, height=height, max_dist=dist * 3.0 + 12.0,
        )
        return out.read_bytes()


def preview(component) -> bytes:
    """Render a PNG preview (bytes), guaranteed within the 512 KiB library cap."""
    data = _preview_png(component)
    if len(data) <= 512 * 1024:
        return data
    from PIL import Image
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGB").resize((240, 180), Image.BILINEAR)
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        data = buf.getvalue()
    if len(data) > 512 * 1024:
        raise ValueError("preview exceeds 512 KiB cap")
    return data


def extract(g: Grid, box, *, id: str, name: str, category: str,
            data_version: int, tags=()) -> dict:
    """Extract a bounded local-origin snapshot recipe from `g` (pure data only)."""
    if not isinstance(g, Grid):
        raise TypeError("source must be a Grid")
    if (not isinstance(box, (tuple, list)) or len(box) != 6
            or any(isinstance(v, bool) or not isinstance(v, int) for v in box)):
        raise ValueError("box must be 6 integers [x0,x1,y0,y1,z0,z1]")
    x0, x1, y0, y1, z0, z1 = (int(v) for v in box)
    lo_x, hi_x = sorted((x0, x1))
    lo_y, hi_y = sorted((y0, y1))
    lo_z, hi_z = sorted((z0, z1))
    for v in (lo_x, lo_y, lo_z, hi_x, hi_y, hi_z):
        if v < 0:
            raise ValueError("box coordinates must be non-negative")
    hi_x, hi_y, hi_z = min(hi_x, g.X - 1), min(hi_y, g.Y - 1), min(hi_z, g.Z - 1)
    if lo_x > hi_x or lo_y > hi_y or lo_z > hi_z:
        raise ValueError("box does not intersect the grid")
    size = [hi_x - lo_x + 1, hi_y - lo_y + 1, hi_z - lo_z + 1]
    if max(size) > MAX_DIM or size[0] * size[1] * size[2] > MAX_VOLUME:
        raise ValueError("extraction box exceeds safety caps")
    states = ["minecraft:air"]
    blocks = []
    for y in range(lo_y, hi_y + 1):
        for x in range(lo_x, hi_x + 1):
            for z in range(lo_z, hi_z + 1):
                state = _check_state(g.get(x, y, z))
                if state == "minecraft:air":
                    continue
                if state not in states:
                    if len(states) >= MAX_SNAPSHOT_STATES:
                        raise ValueError("too many distinct block states in box")
                    states.append(state)
                blocks.append([x - lo_x, y - lo_y, z - lo_z, states.index(state)])
    if len(blocks) > MAX_SNAPSHOT_BLOCKS:
        raise ValueError("too many occupied blocks in box")
    component = {
        "id": _validate_id(id),
        "name": _safe_text(name, "name", 80),
        "version": "1.0.0",
        "category": category if category in CATEGORIES else (_raise_category(category)),
        "tags": [str(t) for t in (tags or ())],
        "description": "从局部体素快照提炼的纯数据构件（自动提取，无代码）。",
        "status": "candidate",
        "minDataVersion": int(data_version),
        "maxDataVersion": int(data_version),
        "recipe": {
            "kind": "snapshot",
            "params": {"size": size, "palette": states, "blocks": blocks},
        },
    }
    if component["minDataVersion"] < 1 or component["minDataVersion"] > 99999:
        raise ValueError("data_version out of range")
    validate(component)
    return component


def _raise_category(value):
    raise ValueError(f"invalid category: {value!r}")
