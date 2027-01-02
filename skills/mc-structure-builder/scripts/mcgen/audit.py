"""Structural audit primitives and a tiny report object.

The checks here are generic building blocks; a project's audit.py combines them
into its own pass/fail list (see references/quality-checklist.md).
"""
from __future__ import annotations

import json
import os

import numpy as np

from .grid import parse_state, canonical_state

FLUIDS = {"minecraft:water", "minecraft:lava", "minecraft:bubble_column"}
NON_SUPPORT_BASES = FLUIDS | {"minecraft:air"}


class AuditReport:
    """Collects named checks and writes the audit_report.json file."""

    def __init__(self, title: str, file: str | None = None, sha256: str | None = None):
        self.title = title
        self.file = file
        self.sha256 = sha256
        self.checks: list[dict] = []

    def check(self, name: str, ok: bool, detail: str = "", data=None, check_id: str | None = None) -> bool:
        entry = {"name": name, "ok": bool(ok), "detail": detail}
        if check_id is not None:
            entry["id"] = check_id
        if data is not None:
            entry["data"] = data
        self.checks.append(entry)
        print(("[PASS] " if ok else "[FAIL] ") + name + ((" — " + detail) if detail else ""))
        return bool(ok)

    @property
    def ok(self) -> bool:
        return all(c["ok"] for c in self.checks)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c["ok"])

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "file": self.file,
            "sha256": self.sha256,
            "checks": self.checks,
            "passed": self.passed,
            "total": len(self.checks),
            "ok": self.ok,
        }

    def save(self, path) -> dict:
        data = self.to_dict()
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        return data

    def print_summary(self) -> None:
        print(f"audit '{self.title}': {self.passed}/{len(self.checks)} passed, ok={self.ok}")


def mask_for_states(grid, states) -> np.ndarray:
    """Boolean mask of cells whose full state equals one of `states`."""
    wanted = {canonical_state(s) for s in states}
    per_palette = np.array([p in wanted for p in grid.palette], dtype=bool)
    return per_palette[grid.blocks]


def solid_mask(grid, *, extra_non_solid=()) -> np.ndarray:
    """Cells that count as structural support: not air, not fluid, not in extra_non_solid."""
    excluded = set(NON_SUPPORT_BASES)
    for s in extra_non_solid:
        excluded.add(parse_state(s)[0] if isinstance(s, str) else s)
    per_palette = np.array([parse_state(p)[0] not in excluded for p in grid.palette], dtype=bool)
    return per_palette[grid.blocks]


def box_mask(grid, x0, x1, y0, y1, z0, z1) -> np.ndarray:
    """Boolean mask for an inclusive box (clipped to grid)."""
    m = np.zeros(grid.blocks.shape, dtype=bool)
    x0, x1 = sorted((max(int(x0), 0), min(int(x1), grid.X - 1)))
    y0, y1 = sorted((max(int(y0), 0), min(int(y1), grid.Y - 1)))
    z0, z1 = sorted((max(int(z0), 0), min(int(z1), grid.Z - 1)))
    if x0 <= x1 and y0 <= y1 and z0 <= z1:
        m[y0:y1 + 1, x0:x1 + 1, z0:z1 + 1] = True
    return m


def foundation_audit(grid, mask, solid=None) -> dict:
    """Every (x,z) column in `mask`: the cell directly under its lowest cell must be solid.

    y=0 counts as grounded. Reports unsupported columns, gap depths and samples.
    """
    mask = np.asarray(mask, dtype=bool)
    if mask.shape != grid.blocks.shape:
        raise ValueError("mask shape does not match grid")
    if solid is None:
        solid = solid_mask(grid)
    present = mask.any(axis=0)  # (X, Z)
    lowest = np.argmax(mask, axis=0)  # first True along y, valid where present
    xs, zs = np.nonzero(present)
    unsupported_columns = []
    samples = []
    max_gap = 0
    no_floor = 0
    for x, z in zip(xs, zs):
        x, z = int(x), int(z)
        y0 = int(lowest[x, z])
        if y0 == 0 or solid[y0 - 1, x, z]:
            continue
        gap = None
        below = np.flatnonzero(solid[:y0, x, z])
        if below.size:
            gap = (y0 - 1) - int(below[-1])
            max_gap = max(max_gap, gap)
        else:
            no_floor += 1
        unsupported_columns.append((x, z))
        if len(samples) < 20:
            samples.append({"x": x, "z": z, "lowest_y": y0, "gap": gap})
    total = int(present.sum())
    return {
        "columns": total,
        "supported": total - len(unsupported_columns),
        "unsupported": len(unsupported_columns),
        "max_gap": max_gap,
        "no_floor": no_floor,
        "samples": samples,
        "unsupported_columns": unsupported_columns,
    }


def support_audit(grid, target_mask, solid=None) -> dict:
    """Every cell in `target_mask` must have a solid cell directly below it (y=0 counts)."""
    target = np.asarray(target_mask, dtype=bool)
    if target.shape != grid.blocks.shape:
        raise ValueError("mask shape does not match grid")
    if solid is None:
        solid = solid_mask(grid)
    solid = np.asarray(solid, dtype=bool)
    supported = np.zeros_like(target)
    supported[1:] = solid[:-1]
    supported[0] = True
    bad = target & ~supported
    coords = np.argwhere(bad)
    samples = [{"x": int(x), "y": int(y), "z": int(z)} for y, x, z in coords[:20]]
    return {
        "cells": int(target.sum()),
        "unsupported": int(bad.sum()),
        "samples": samples,
    }


def base_counts(grid) -> dict:
    """Aggregate block counts by base id (ignores properties such as facing/level).

    Useful for exquisite-detail evidence: how many stairs/slabs/walls/fluids/lights/plants
    a build actually uses.
    """
    bases = [parse_state(p)[0] for p in grid.palette]
    per_palette = np.bincount(grid.blocks.ravel(), minlength=len(grid.palette))
    totals: dict[str, int] = {}
    for base, count in zip(bases, per_palette):
        if count and base != "minecraft:air":
            totals[base] = totals.get(base, 0) + int(count)
    return dict(sorted(totals.items(), key=lambda kv: (-kv[1], kv[0])))


def _containment_audit(grid, fluid_bases) -> dict:
    bases = [parse_state(p)[0] for p in grid.palette]
    fluid = np.array([b in fluid_bases for b in bases], dtype=bool)[grid.blocks]
    total = int(fluid.sum())
    if total == 0:
        return {"fluid_cells": 0, "by_type": {}, "leaks": 0, "samples": []}
    solid = solid_mask(grid)
    solid_or_fluid = solid | fluid
    bad = np.zeros(grid.blocks.shape, dtype=bool)
    X, Y, Z = grid.X, grid.Y, grid.Z
    # below
    bad[0] |= fluid[0]
    bad[1:] |= fluid[1:] & ~solid_or_fluid[:-1]
    # horizontal boundary
    bad[:, 0, :] |= fluid[:, 0, :]
    bad[:, X - 1, :] |= fluid[:, X - 1, :]
    bad[:, :, 0] |= fluid[:, :, 0]
    bad[:, :, Z - 1] |= fluid[:, :, Z - 1]
    # horizontal neighbours
    if X > 1:
        bad[:, :X - 1, :] |= fluid[:, :X - 1, :] & ~solid_or_fluid[:, 1:, :]
        bad[:, 1:, :] |= fluid[:, 1:, :] & ~solid_or_fluid[:, :-1, :]
    if Z > 1:
        bad[:, :, :Z - 1] |= fluid[:, :, :Z - 1] & ~solid_or_fluid[:, :, 1:]
        bad[:, :, 1:] |= fluid[:, :, 1:] & ~solid_or_fluid[:, :, :-1]
    coords = np.argwhere(bad)
    samples = [{"x": int(x), "y": int(y), "z": int(z)} for y, x, z in coords[:20]]
    per_palette = np.bincount(grid.blocks[fluid].ravel(), minlength=len(grid.palette))
    by_type = {bases[i]: int(c) for i, c in enumerate(per_palette) if c and bases[i] in fluid_bases}
    return {"fluid_cells": total, "by_type": by_type, "leaks": int(bad.sum()), "samples": samples}


def fluid_containment_audit(grid, fluid_bases=("minecraft:water", "minecraft:lava")) -> dict:
    """Fluid source cells (water, lava, ...) must have solid or same-kind fluid on all
    four horizontal sides and below. Out-of-bounds horizontal neighbours count as leaks.

    Fluid cells may be contained by solid blocks or by any audited fluid cell.
    """
    bases = {parse_state(p)[0] for p in fluid_bases}
    return _containment_audit(grid, bases)


def water_containment_audit(grid, water_bases=("minecraft:water",)) -> dict:
    """Backward-compatible water-only containment audit (returns water_cells key)."""
    bases = {parse_state(p)[0] for p in water_bases}
    res = _containment_audit(grid, bases)
    return {"water_cells": res["fluid_cells"], "by_type": res["by_type"],
            "leaks": res["leaks"], "samples": res["samples"]}


_DIRS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
_TALL_PLANTS = {"sunflower", "lilac", "rose_bush", "peony", "tall_grass", "large_fern", "pitcher_plant"}


def coverage_audit(grid, ground_y: int | None = None) -> dict:
    """Site-density metrics for E7: how much of the buildable plot is actually used.

    ground_y: main ground/floor layer (y with the most non-air cells when omitted).
    Returns:
      ground_coverage          non-air fraction on that layer (paths/plazas/water/garden count),
      above_ground_coverage    columns (x,z) that have any non-air block above that layer,
      whole_coverage           columns with any non-air block anywhere,
      blank_ground_columns     ground cells that are air with nothing above (empty lots),
      blank_ground_coverage    their fraction.
    """
    occ = grid.blocks != 0
    X, Y, Z = grid.X, grid.Y, grid.Z
    layer_counts = occ.sum(axis=(1, 2))
    if ground_y is None:
        ground_y = int(np.argmax(layer_counts))
    ground_y = int(ground_y)
    if not 0 <= ground_y < Y:
        raise IndexError(f"ground_y {ground_y} outside 0..{Y - 1}")
    ground = occ[ground_y]
    above = occ[ground_y + 1:].any(axis=0) if ground_y + 1 < Y else np.zeros((X, Z), dtype=bool)
    whole = occ.any(axis=0)
    cells = X * Z
    blank = ~(ground | above)
    return {
        "ground_y": ground_y,
        "ground_cells": cells,
        "ground_non_air": int(ground.sum()),
        "ground_coverage": round(float(ground.mean()), 4),
        "above_ground_columns": int(above.sum()),
        "above_ground_coverage": round(float(above.mean()), 4),
        "whole_columns": int(whole.sum()),
        "whole_coverage": round(float(whole.mean()), 4),
        "blank_ground_columns": int(blank.sum()),
        "blank_ground_coverage": round(float(blank.mean()), 4),
        "non_air": int(occ.sum()),
    }


def orientation_audit(grid, allow=()) -> dict:
    """Check orientation/paired-state invariants of orientation-sensitive blocks.

    Covered:
      * stairs: state must carry facing/half/shape; for half=bottom the full-block/high side
        (`facing`) must continue into a solid/stair at the same level or one level up in the
        facing direction (flight/landing/roof slope/against a wall). For half=top the mirror
        condition is used (same level or one level down). `allow` lists (x,y,z) decorative
        exceptions that are skipped for stairs.
      * doors: lower/upper pair at y / y+1, same base + facing + hinge + open + powered +
        waterlogged.
      * beds: foot + head adjacent along facing, same base and facing.
      * tall plants (sunflower/lilac/rose_bush/peony/tall_grass/large_fern/pitcher_plant):
        lower at y + upper at y+1, both carrying half=lower/upper.
    Returns counts, problem total and up to 40 problem samples.
    """
    X, Y, Z = grid.X, grid.Y, grid.Z
    solid = solid_mask(grid)
    allow_set = {(int(a), int(b), int(c)) for a, b, c in allow}
    problems: list[dict] = []
    problem_count = 0
    counts = {"doors_checked": 0, "beds_checked": 0, "plants_checked": 0, "stairs_checked": 0}

    def problem(kind, x, y, z, detail=""):
        nonlocal problem_count
        problem_count += 1
        if len(problems) < 40:
            problems.append({"kind": kind, "pos": (int(x), int(y), int(z)), "detail": detail})

    def inb(x, y, z):
        return 0 <= x < X and 0 <= y < Y and 0 <= z < Z

    def info(x, y, z):
        if not inb(x, y, z):
            return None, {}
        return parse_state(grid.palette[int(grid.blocks[y, x, z])])

    def boolv(props, key):
        return str(props.get(key, "false")).lower() == "true"

    # index palette entries once
    parsed = [parse_state(p) for p in grid.palette]
    for idx, (state, (base, props)) in enumerate(zip(grid.palette, parsed)):
        if idx == 0:
            continue
        name = base.rsplit(":", 1)[-1]
        if name not in _TALL_PLANTS and not name.endswith(("_door", "_stairs", "_bed")):
            continue
        coords = np.argwhere(grid.blocks == idx)
        if base.endswith("_door"):
            if "facing" not in props or "half" not in props or "hinge" not in props:
                for y, x, z in coords[:10]:
                    problem("door_missing_props", x, y, z, f"{state}: 门必须写全 facing/half/hinge/open/powered")
                continue
            half = props.get("half")
            for y, x, z in coords:
                y, x, z = int(y), int(x), int(z)
                if half == "lower":
                    counts["doors_checked"] += 1
                    ub, up = info(x, y + 1, z)
                    if ub != base or up.get("half") != "upper":
                        problem("door_pair", x, y, z, f"门下半应在 y+1 有同材质上半；实际上方为 {ub} {up}")
                    else:
                        for k, dflt in (("facing", "north"), ("hinge", "left"), ("open", "false"),
                                        ("powered", "false"), ("waterlogged", "false")):
                            a = props.get(k, dflt)
                            b = up.get(k, dflt)
                            if k in ("open", "powered", "waterlogged"):
                                a = str(a).lower(); b = str(b).lower()
                            if a != b:
                                problem("door_pair", x, y, z, f"门下/上半 {k} 不一致: {a!r} vs {b!r}")
                elif half == "upper":
                    counts["doors_checked"] += 1
                    lb, lp = info(x, y - 1, z)
                    if lb != base or lp.get("half") != "lower":
                        problem("door_pair", x, y, z, f"门上半个下方没有同材质下半（下半为 {lb}）")
                else:
                    problem("door_props", x, y, z, f"{state}: half 只能是 lower/upper")
        elif base.endswith("_bed"):
            if "facing" not in props or "part" not in props:
                for y, x, z in coords[:10]:
                    problem("bed_missing_props", x, y, z, f"{state}: 床必须写全 facing/part=foot/head")
                continue
            facing = props.get("facing")
            if facing not in _DIRS:
                for y, x, z in coords[:10]:
                    problem("bed_props", x, y, z, f"{state}: facing 非法")
                continue
            dx, dz = _DIRS[facing]
            part = props.get("part")
            if part not in ("foot", "head"):
                for y, x, z in coords[:10]:
                    problem("bed_props", x, y, z, f"{state}: part 只能是 foot/head")
                continue
            for y, x, z in coords:
                y, x, z = int(y), int(x), int(z)
                if part == "foot":
                    counts["beds_checked"] += 1
                    hb, hp = info(x + dx, y, z + dz)
                    if hb != base or hp.get("part") != "head" or hp.get("facing") != facing:
                        problem("bed_pair", x, y, z,
                                f"床头应在脚+{facing}方向相邻且同朝向；实际 {hb} {hp}")
                else:
                    fb, fp = info(x - dx, y, z - dz)
                    if fb != base or fp.get("part") != "foot" or fp.get("facing") != facing:
                        problem("bed_pair", x, y, z,
                                f"床脚应在头-{facing}方向相邻且同朝向；实际 {fb} {fp}")
        elif name in _TALL_PLANTS:
            if "half" not in props:
                for y, x, z in coords[:10]:
                    problem("plant_missing_props", x, y, z, f"{state}: 两格高植物必须写 half=lower/upper")
                continue
            half = props.get("half")
            for y, x, z in coords:
                y, x, z = int(y), int(x), int(z)
                if half == "lower":
                    counts["plants_checked"] += 1
                    ub, up = info(x, y + 1, z)
                    if ub != base or up.get("half") != "upper":
                        problem("plant_pair", x, y, z, f"高植物下半上方应为同种 half=upper；实际 {ub} {up}")
                elif half == "upper":
                    lb, lp = info(x, y - 1, z)
                    if lb != base or lp.get("half") != "lower":
                        problem("plant_pair", x, y, z, f"高植物上半下方应为同种 half=lower；实际 {lb}")
                else:
                    problem("plant_props", x, y, z, f"{state}: half 只能是 lower/upper")
        elif base.endswith("_stairs"):
            if not all(k in props for k in ("facing", "half", "shape")):
                for y, x, z in coords[:10]:
                    problem("stairs_missing_props", x, y, z,
                            f"{state}: 楼梯必须写全 facing/half/shape（建议用 mcgen.shapes.stairs/stair_flight）")
                continue
            facing = props.get("facing")
            half = props.get("half")
            if facing not in _DIRS or half not in ("bottom", "top") or props.get("shape") not in (
                    "straight", "inner_left", "inner_right", "outer_left", "outer_right"):
                for y, x, z in coords[:10]:
                    problem("stairs_props", x, y, z, f"{state}: facing/half/shape 取值非法")
                continue
            dx, dz = _DIRS[facing]
            for y, x, z in coords:
                y, x, z = int(y), int(x), int(z)
                if (x, y, z) in allow_set:
                    continue
                counts["stairs_checked"] += 1
                fx, fz = x + dx, z + dz
                same = inb(fx, y, fz) and bool(solid[y, fx, fz])
                if half == "bottom":
                    up = inb(fx, y + 1, fz) and bool(solid[y + 1, fx, fz])
                    ok = same or up
                    hint = f"facing={facing} 应为上坡/高侧方向；其前方({fx},{y},{fz})或({fx},{y + 1},{fz})应接实体/下一级/平台"
                else:
                    dn = inb(fx, y - 1, fz) and bool(solid[y - 1, fx, fz])
                    ok = same or dn
                    hint = f"half=top facing={facing} 为倒置楼梯全方块侧；其前方同层或下方应接实体/平台/下一级"
                if not ok:
                    problem("stairs_facing", x, y, z, hint)
    return {**counts, "problems": problem_count, "samples": problems}


def flood_from_seeds(grid, seeds, passable=None) -> np.ndarray:
    """6-neighbour flood fill over `passable` cells.

    passable: bool mask, or list of block states treated as passable; default = all
    non-solid cells (air and fluids). seeds: iterable of (x,y,z) or a boolean mask.
    Returns a boolean mask of reachable cells.
    """
    shape = grid.blocks.shape
    if passable is None:
        passable = ~solid_mask(grid)
    elif not isinstance(passable, np.ndarray):
        passable = mask_for_states(grid, passable)
    passable = np.ascontiguousarray(passable, dtype=bool)
    if passable.shape != shape:
        raise ValueError("passable mask shape does not match grid")
    seed_mask = np.zeros(shape, dtype=bool)
    if isinstance(seeds, np.ndarray) and seeds.dtype == bool and seeds.shape == shape:
        seed_mask = seeds & passable
    else:
        for x, y, z in seeds:
            x, y, z = int(x), int(y), int(z)
            if 0 <= x < grid.X and 0 <= y < grid.Y and 0 <= z < grid.Z and passable[y, x, z]:
                seed_mask[y, x, z] = True
    if not seed_mask.any():
        return np.zeros(shape, dtype=bool)
    try:
        from scipy import ndimage  # optional acceleration
        labels, _ = ndimage.label(passable, structure=ndimage.generate_binary_structure(3, 1))
        ids = np.unique(labels[seed_mask])
        ids = ids[ids != 0]
        return np.isin(labels, ids)
    except Exception:  # noqa: BLE001 - fall back to pure-python BFS
        pass
    from collections import deque
    reached = seed_mask.copy()
    dq = deque((int(x), int(y), int(z)) for y, x, z in np.argwhere(seed_mask))
    X, Y, Z = grid.X, grid.Y, grid.Z
    while dq:
        x, y, z = dq.popleft()
        if x + 1 < X and passable[y, x + 1, z] and not reached[y, x + 1, z]:
            reached[y, x + 1, z] = True; dq.append((x + 1, y, z))
        if x - 1 >= 0 and passable[y, x - 1, z] and not reached[y, x - 1, z]:
            reached[y, x - 1, z] = True; dq.append((x - 1, y, z))
        if y + 1 < Y and passable[y + 1, x, z] and not reached[y + 1, x, z]:
            reached[y + 1, x, z] = True; dq.append((x, y + 1, z))
        if y - 1 >= 0 and passable[y - 1, x, z] and not reached[y - 1, x, z]:
            reached[y - 1, x, z] = True; dq.append((x, y - 1, z))
        if z + 1 < Z and passable[y, x, z + 1] and not reached[y, x, z + 1]:
            reached[y, x, z + 1] = True; dq.append((x, y, z + 1))
        if z - 1 >= 0 and passable[y, x, z - 1] and not reached[y, x, z - 1]:
            reached[y, x, z - 1] = True; dq.append((x, y, z - 1))
    return reached


def reach_summary(reached, targets) -> dict:
    """Summarise how many `targets` cells are in `reached`."""
    reached = np.asarray(reached, dtype=bool)
    targets = np.asarray(targets, dtype=bool)
    missed = targets & ~reached
    coords = np.argwhere(missed)
    return {
        "targets": int(targets.sum()),
        "reached": int((targets & reached).sum()),
        "unreached": int(missed.sum()),
        "samples": [{"x": int(x), "y": int(y), "z": int(z)} for y, x, z in coords[:20]],
    }


# ---------------------------------------------------------------------------
# Player-scale circulation, stair realism, entrance quality and aesthetic rubric
# ---------------------------------------------------------------------------

# Blocks with no collision box (player body can occupy the cell). Torches, plants,
# carpets, signs, open trapdoors/doors etc. are non-blocking.
_NON_COLLIDING = {
    "air", "cave_air", "void_air", "water", "bubble_column",
    "torch", "wall_torch", "soul_torch", "soul_wall_torch", "redstone_torch", "redstone_wall_torch",
    "lantern", "soul_lantern", "chain", "end_rod", "lightning_rod", "lever", "tripwire_hook",
    "tripwire", "string", "redstone_wire", "lily_pad", "short_grass", "tall_grass", "fern",
    "large_fern", "dead_bush", "dandelion", "poppy", "blue_orchid", "allium", "azure_bluet",
    "red_tulip", "orange_tulip", "white_tulip", "pink_tulip", "oxeye_daisy", "cornflower",
    "lily_of_the_valley", "wither_rose", "torchflower", "sunflower", "lilac", "rose_bush", "peony",
    "pitcher_plant", "brown_mushroom", "red_mushroom", "crimson_fungus", "warped_fungus",
    "crimson_roots", "warped_roots", "nether_sprouts", "sugar_cane", "kelp", "seagrass",
    "tall_seagrass", "sweet_berry_bush", "hanging_roots", "small_dripleaf", "glow_lichen",
    "moss_carpet", "pink_petals", "wildflowers", "leaf_litter", "cactus_flower", "candle_cake",
    "snow", "ladder", "vine", "scaffolding", "bell", "flower_pot", "player_head", "skeleton_skull",
    "wither_skeleton_skull", "zombie_head", "creeper_head", "dragon_head", "piglin_head",
}
_NON_COLLIDING_SUFFIXES = (
    "_torch", "_sign", "_banner", "_button", "_pressure_plate", "_carpet", "_sapling", "_candle",
    "_tulip", "_petals", "_mushroom", "_coral", "_coral_fan", "_vines", "_vine", "_lichen",
    "_roots", "_sprouts", "_grass", "_fern", "_flower", "_fungus",
)
_BLOCKER_NAMES = {"iron_bars", "cactus", "bamboo", "cobweb", "powder_snow"}
_LIGHT_NAMES = {
    "sea_lantern", "glowstone", "shroomlight", "lantern", "soul_lantern", "torch", "wall_torch",
    "soul_torch", "soul_wall_torch", "redstone_lamp", "copper_bulb", "campfire", "soul_campfire",
    "end_rod", "beacon", "conduit", "glow_berries", "jack_o_lantern", "crying_obsidian",
}


def _classify_state(state: str):
    """Return (passable_for_body, support_height, is_full_solid, is_door, is_stair)."""
    base, props = parse_state(state)
    name = base.rsplit(":", 1)[-1]
    if name in ("air", "cave_air", "void_air", "water", "bubble_column"):
        return True, 0.0, False, False, False
    if name == "lava":
        return False, 0.0, False, False, False
    if name.endswith("_door"):
        unlocked = name != "iron_door" or props.get("open") == "true"
        return unlocked, 0.0, False, True, False
    if name.endswith("_trapdoor"):
        return props.get("open") == "true", 0.0, False, False, False
    if name in ("chain", "iron_chain", "lantern", "soul_lantern", "lightning_rod", "end_rod", "bell", "flower_pot", "candle") or name.endswith(("_candle", "_head", "_skull")):
        return False, 0.0, False, False, False
    if name.endswith("_fence_gate"):
        return str(props.get("open", "false")).lower() == "true", 0.0, False, False, False
    if name.endswith("_stairs"):
        h = 0.5 if props.get("half", "bottom") == "bottom" else 1.0
        return False, h, False, False, True
    if name.endswith("_slab"):
        typ = props.get("type", "bottom")
        if typ == "double":
            return False, 1.0, True, False, False
        return False, 0.5 if typ == "bottom" else 1.0, False, False, False
    if name.endswith("_bed"):
        return False, 0.5625, False, False, False
    if name in _NON_COLLIDING or name.endswith(_NON_COLLIDING_SUFFIXES):
        return True, 0.0, False, False, False
    if name.endswith("_fence") or name.endswith("_wall") or name.endswith("_pane") or name.endswith("_bars") \
            or name in _BLOCKER_NAMES:
        return False, 0.0, False, False, False
    return False, 1.0, True, False, False


def _grid_profiles(grid) -> dict:
    classified = [_classify_state(s) for s in grid.palette]
    pass_pal = np.array([c[0] for c in classified], dtype=bool)
    sup_pal = np.array([c[1] for c in classified], dtype=np.float32)
    full_pal = np.array([c[2] for c in classified], dtype=bool)
    door_pal = np.array([c[3] for c in classified], dtype=bool)
    stair_pal = np.array([c[4] for c in classified], dtype=bool)
    b = grid.blocks
    return {
        "passable": pass_pal[b],
        "support_h": sup_pal[b],
        "full_solid": full_pal[b],
        "door": door_pal[b],
        "stair": stair_pal[b],
    }


def passable_mask(grid) -> np.ndarray:
    """Boolean mask of cells a player body can occupy (air, doors, open gates, plants...)."""
    return np.array([_classify_state(p)[0] for p in grid.palette], dtype=bool)[grid.blocks]


def walkability_audit(grid, seeds, targets=None, *, region=None, max_drop: float = 3.0,
                      max_step: float = 1.0) -> dict:
    """Player-scale walkability BFS (C6).

    Models a Minecraft player (1 block wide, 1.8 tall -> needs two passable cells above
    the support block), step-up up to 0.5 without jumping, jump up to 1.0 block, and
    safe drop up to 3 blocks. Bottom stairs/slabs are 0.5 support; full blocks are 1.0.
    Doors are treated as openable; open trapdoors/plants/carpets are non-blocking;
    closed fence gates, fences, walls, panes and fluids other than water block movement.

    seeds / targets: (x, y, z) feet coordinates (the cell the player's feet occupy).
    region: optional (x0, x1, y0, y1, z0, z1) inclusive box to restrict the graph.
    Returns pure-python summary: nodes_total, reachable_nodes, seeds_used, targets,
    reached_targets, unreached, samples.
    """
    from collections import deque

    passable = passable_mask(grid)
    heights = np.array([_classify_state(p)[1] for p in grid.palette], dtype=np.float32)
    support = (heights > 0)[grid.blocks]
    Y, X, Z = grid.blocks.shape
    node = support
    node[:-1] &= passable[1:]
    node[:-2] &= passable[2:]
    if region is not None:
        x0, x1, y0, y1, z0, z1 = (int(v) for v in region)
        m = np.zeros_like(node)
        m[max(0, y0):min(Y, y1 + 1), max(0, x0):min(X, x1 + 1), max(0, z0):min(Z, z1 + 1)] = True
        node &= m
    visited = np.zeros((Y, X, Z), dtype=bool)
    dq = deque()

    def feet_to_node(x, y, z):
        x, y, z = int(x), int(y), int(z)
        sy = y - 1  # exact feet position; do not silently stand ON an obstruction
        if 0 <= sy < Y and 0 <= x < X and 0 <= z < Z and node[sy, x, z]:
            return (x, sy, z)
        return None

    seeds_used = 0
    for seed in seeds or ():
        nd = feet_to_node(*seed)
        if nd is not None and not visited[nd[1], nd[0], nd[2]]:
            visited[nd[1], nd[0], nd[2]] = True
            dq.append(nd)
            seeds_used += 1
    dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
    while dq:
        x, sy, z = dq.popleft()
        s0 = sy + float(heights[grid.blocks[sy, x, z]])
        lo = max(0, sy - int(max_drop + .5))
        hi = min(Y - 1, sy + int(max_step + .5))
        for dx, dz in dirs:
            nx, nz = x + dx, z + dz
            if not (0 <= nx < X and 0 <= nz < Z):
                continue
            for ny in range(lo, hi + 1):
                if not node[ny, nx, nz] or visited[ny, nx, nz]:
                    continue
                diff = (ny + float(heights[grid.blocks[ny, nx, nz]])) - s0
                # Headroom has to exist through the transition, not only at both ends.
                if ny > sy and not passable[sy+3:ny+3, x, z].all():
                    continue
                if sy > ny and not passable[ny+3:sy+3, nx, nz].all():
                    continue
                if -max_drop - 1e-6 <= diff <= max_step + 1e-6:
                    visited[ny, nx, nz] = True
                    dq.append((nx, ny, nz))
    nodes_total = int(node.sum())
    reachable = int(visited.sum())
    targets = list(targets or ())
    reached_targets = 0
    samples = []
    for t in targets:
        nd = feet_to_node(*t)
        ok = nd is not None and bool(visited[nd[1], nd[0], nd[2]])
        if ok:
            reached_targets += 1
        elif len(samples) < 20:
            samples.append({"target": [int(v) for v in t], "reason": "not a standable node" if nd is None else "unreachable"})
    return {
        "nodes_total": nodes_total,
        "reachable_nodes": reachable,
        "seeds_used": seeds_used,
        "targets": len(targets),
        "reached_targets": reached_targets,
        "unreached": len(targets) - reached_targets,
        "samples": samples,
        "model": f"two-cell clearance; rise<={max_step}; drop<={max_drop}; closed iron doors block; approximate stairs/slabs",
    }


def _stair_key(state: str):
    base, props = parse_state(state)
    return (base, props.get("facing"), props.get("half", "bottom"))


def _in_boxes(x, y, z, boxes) -> bool:
    for box in boxes or ():
        if len(box) != 6:
            continue
        x0, x1, y0, y1, z0, z1 = box
        if min(x0, x1) <= x <= max(x0, x1) and min(y0, y1) <= y <= max(y0, y1) and min(z0, z1) <= z <= max(z0, z1):
            return True
    return False


def _bbox_in_boxes(x0, x1, y0, y1, z0, z1, boxes) -> bool:
    for box in boxes or ():
        if len(box) != 6:
            continue
        bx0, bx1, by0, by1, bz0, bz1 = box
        if min(bx0, bx1) <= x0 and x1 <= max(bx0, bx1) and min(by0, by1) <= y0 and y1 <= max(by0, by1) \
                and min(bz0, bz1) <= z0 and z1 <= max(bz0, bz1):
            return True
    return False


def attachment_audit(grid, allow_floating_boxes=(), min_floating_size: int = 32,
                     allow_ungrounded_large: bool = False) -> dict:
    """B5 floating / disconnected decoration audit.

    Labels all non-air blocks by 6-neighbour face connectivity. Every component must either
    reach the bottom layer (y=0, i.e. grounded through terrain/foundation) or be an explicitly
    declared floating structure:
      * small ungrounded components (< min_floating_size, default 32 blocks) are flagged as
        `floating_component` — e.g. a red block, carpet or candle hovering above a table with
        air underneath (must sit on a support or attach via chain/wall/bracket);
      * large ungrounded components (>= min_floating_size) are flagged as
        `floating_structure_undeclared` unless their bounding box is inside
        allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...] (user-approved floating islands)
        or allow_ungrounded_large=True.
    Returns {"components", "grounded", "ungrounded_large", "allowed_floating",
             "problems", "samples", "ok"}.
    """
    occ = grid.blocks != 0
    Y, X, Z = occ.shape
    total = int(occ.sum())
    problems = []
    problem_count = 0
    if total == 0:
        return {"components": 0, "grounded": 0, "ungrounded_large": 0, "allowed_floating": 0,
                "problems": 0, "samples": [], "ok": True}
    comps = []  # list of (size, (x0,x1,y0,y1,z0,z1), sample(x,y,z))
    try:
        from scipy import ndimage
        structure = ndimage.generate_binary_structure(3, 1)
        labels, ncomp = ndimage.label(occ, structure=structure)
        counts = np.bincount(labels.ravel(), minlength=ncomp + 1)
        objects = ndimage.find_objects(labels)
        for cid in range(1, ncomp + 1):
            size = int(counts[cid])
            if size <= 0:
                continue
            sl = objects[cid - 1]
            y0, y1 = int(sl[0].start), int(sl[0].stop - 1)
            x0, x1 = int(sl[1].start), int(sl[1].stop - 1)
            z0, z1 = int(sl[2].start), int(sl[2].stop - 1)
            sub = labels[sl] == cid
            idx = np.unravel_index(sub.argmax(), sub.shape)
            sample = (x0 + int(idx[1]), y0 + int(idx[0]), z0 + int(idx[2]))
            comps.append((size, (x0, x1, y0, y1, z0, z1), sample))
    except Exception:  # noqa: BLE001 - pure python fallback
        from collections import deque
        seen = np.zeros_like(occ)
        for sy, sx, sz in ((y, int(x), int(z)) for y in range(Y)
                           for x, z in np.argwhere(occ[y] & ~seen[y])):
            if seen[sy, sx, sz]:
                continue
            dq = deque([(sx, sy, sz)])
            seen[sy, sx, sz] = True
            size = 0
            bx0 = bx1 = sx; by0 = by1 = sy; bz0 = bz1 = sz
            while dq:
                x, y, z = dq.popleft()
                size += 1
                bx0, bx1 = min(bx0, x), max(bx1, x)
                by0, by1 = min(by0, y), max(by1, y)
                bz0, bz1 = min(bz0, z), max(bz1, z)
                for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
                    if 0 <= nx < X and 0 <= ny < Y and 0 <= nz < Z and occ[ny, nx, nz] and not seen[ny, nx, nz]:
                        seen[ny, nx, nz] = True
                        dq.append((nx, ny, nz))
            comps.append((size, (bx0, bx1, by0, by1, bz0, bz1), (sx, sy, sz)))
    grounded = 0
    ungrounded_large = 0
    allowed_floating = 0
    for size, (x0, x1, y0, y1, z0, z1), sample in comps:
        if y0 == 0:
            grounded += 1
            continue
        if _bbox_in_boxes(x0, x1, y0, y1, z0, z1, allow_floating_boxes):
            allowed_floating += 1
            continue
        if size >= int(min_floating_size):
            ungrounded_large += 1
            if allow_ungrounded_large:
                continue
            problem_count += 1
            if len(problems) < 40:
                problems.append({
                    "kind": "floating_structure_undeclared",
                    "pos": list(sample), "size": size,
                    "bbox": {"x": [x0, x1], "y": [y0, y1], "z": [z0, z1]},
                    "detail": (f"未接地的独立结构（{size} 块，bbox x[{x0}..{x1}] y[{y0}..{y1}] z[{z0}..{z1}]）："
                               "若这是用户明确同意的浮空岛/浮空结构，请用 attachment_audit(g, allow_floating_boxes=[...]) "
                               "或 allow_ungrounded_large=True 显式声明；否则用支撑/地基/桥梁/塔身与地面或主体连接"),
                })
        else:
            problem_count += 1
            if len(problems) < 40:
                problems.append({
                    "kind": "floating_component",
                    "pos": list(sample), "size": size,
                    "bbox": {"x": [x0, x1], "y": [y0, y1], "z": [z0, z1]},
                    "detail": (f"悬空小构件/装饰（{size} 块，位置 {list(sample)}）：与地面及主体完全不相连（6 邻域无接触）。"
                               "悬浮的方块/地毯/蜡烛/家具/花盆等必须有支撑面，或用链条/墙挂/支架/桌面与主体连接；"
                               "不要凭空空放"),
                })
    return {
        "components": len(comps),
        "grounded": grounded,
        "ungrounded_large": ungrounded_large,
        "allowed_floating": allowed_floating,
        "problems": problem_count,
        "samples": problems,
        "ok": problem_count == 0,
    }


def stair_audit(grid, allow_solid_wedges=(), *, decorative=()) -> dict:
    """Stair realism audit (C7).

    Checks every stair block: supported from below, >=2 passable cells headroom above
    (bottom stairs), top landing in facing direction, bottom approach floor, flight width
    (1-wide flagged, 2-wide advisory). Also detects "solid wedge" pseudo-stairs: a thick
    stepped mass of full blocks under a ceiling (like a staircase-shaped wall) which a
    player cannot use as a staircase; such decorative terraces must be explicitly listed
    in allow_solid_wedges=[(x0,x1,y0,y1,z0,z1), ...] and justified in the audit detail.
    """
    prof = _grid_profiles(grid)
    passable = prof["passable"]
    sup_h = prof["support_h"]
    full_solid = prof["full_solid"]
    stair_mask = prof["stair"]
    blocks = grid.blocks
    Y, X, Z = blocks.shape
    problems = []
    warnings = []
    counts = {"problems": 0, "warnings": 0}
    stairs_checked = 0
    width_hist: dict[int, int] = {}
    flights_top = 0
    ornaments = {tuple(p) for p in decorative}

    def add(kind, x, y, z, detail, *, warning=False):
        entry = {"kind": kind, "pos": [int(x), int(y), int(z)], "detail": detail}
        if warning:
            counts["warnings"] += 1
            if len(warnings) < 40:
                warnings.append(entry)
        else:
            counts["problems"] += 1
            if len(problems) < 60:
                problems.append(entry)

    for y, x, z in np.argwhere(stair_mask):
        y, x, z = int(y), int(x), int(z)
        if (x, y, z) in ornaments:
            continue
        stairs_checked += 1
        state = grid.palette[int(blocks[y, x, z])]
        base, props = parse_state(state)
        facing = props.get("facing")
        half = props.get("half", "bottom")
        if facing not in _DIRS:
            continue
        dx, dz = _DIRS[facing]
        # support below
        if y == 0 or not (float(sup_h[y - 1, x, z]) > 0):
            add("stair_unsupported", x, y, z, f"{state} 下方 ({x},{y - 1},{z}) 没有实体支撑（楼梯悬空/缺少梯梁）")
        # headroom
        ok1 = (y + 1 >= Y) or bool(passable[y + 1, x, z])
        ok2 = (y + 2 >= Y) or bool(passable[y + 2, x, z])
        if not (ok1 and ok2):
            add("stair_headroom", x, y, z,
                f"楼梯上方净空不足：({x},{y + 1},{z}) 或 ({x},{y + 2},{z}) 被阻挡；玩家 1.8 格高无法通过，必须留出至少 2 格可通行净空")
        # width (perpendicular to facing)
        perp = (0, 1) if dx != 0 else (1, 0)
        key = _stair_key(state)
        width = 1
        for sgn in (1, -1):
            px, pz = x + perp[0] * sgn, z + perp[1] * sgn
            while 0 <= px < X and 0 <= pz < Z and stair_mask[y, px, pz] \
                    and _stair_key(grid.palette[int(blocks[y, px, pz])]) == key:
                width += 1
                px += perp[0] * sgn
                pz += perp[1] * sgn
        width_hist[width] = width_hist.get(width, 0) + 1
        if width < 2:
            add("stair_too_narrow", x, y, z,
                f"楼梯净宽只有 {width} 格；主要/公共楼梯建议 ≥3 格宽，塔内服务梯至少 2 格宽，1 格宽极易卡人且观感差")
        elif width == 2:
            add("stair_narrow_2", x, y, z, "楼梯净宽 2 格，可用但偏窄；主要楼梯建议 ≥3 格", warning=True)
        # top landing
        fx, fz = x + dx, z + dz
        next_is_stair = 0 <= y + 1 < Y and 0 <= fx < X and 0 <= fz < Z and bool(stair_mask[y + 1, fx, fz])
        if not next_is_stair:
            flights_top += 1
            landing_ok = (0 <= fx < X and 0 <= fz < Z and float(sup_h[y, fx, fz]) > 0
                          and (y + 1 >= Y or bool(passable[y + 1, fx, fz]))
                          and (y + 2 >= Y or bool(passable[y + 2, fx, fz])))
            if not landing_ok:
                add("stair_no_landing", x, y, z,
                    f"顶层踏步 facing={facing} 前方 ({fx},{y},{fz}) 没有同层平台/落脚面（或平台上方净空不足），楼梯无法走上楼层")
        # bottom approach
        bx, bz = x - dx, z - dz
        prev_is_stair = 0 <= y - 1 < Y and 0 <= bx < X and 0 <= bz < Z and bool(stair_mask[y - 1, bx, bz])
        if not prev_is_stair:
            approach_ok = (0 <= bx < X and 0 <= bz < Z and y - 1 >= 0 and float(sup_h[y - 1, bx, bz]) > 0
                           and bool(passable[y, bx, bz]) and (y + 1 >= Y or bool(passable[y + 1, bx, bz])))
            if not approach_ok:
                add("stair_no_approach", x, y, z,
                    f"底层踏步后方 ({bx},{y - 1},{bz}) 没有可站立的地面/通道，玩家无法走到楼梯起点")

    # ---- solid wedge pseudo-stair detection ----
    air_above = np.ones_like(full_solid)
    air_above[:-1] = passable[1:]
    depth2 = np.zeros_like(full_solid)
    depth2[2:] = full_solid[:-2] & full_solid[1:-1]
    exposed_mask = full_solid & air_above & depth2
    has = exposed_mask.any(axis=0)
    top_idx = (Y - 1) - np.argmax(exposed_mask[::-1], axis=0)
    exposed = np.where(has, top_idx, -1).astype(int)
    wedges = []
    wedge_problem_count = 0
    for dx, dz in ((1, 0), (0, 1)):
        seen = np.zeros((X, Z), dtype=bool)
        for x in range(X):
            for z in range(Z):
                if seen[x, z] or exposed[x, z] < 0:
                    continue
                run = [(x, z)]
                cx, cz = x, z
                while True:
                    nx, nz = cx + dx, cz + dz
                    if 0 <= nx < X and 0 <= nz < Z and exposed[nx, nz] == exposed[cx, cz] + 1:
                        run.append((nx, nz))
                        cx, cz = nx, nz
                    else:
                        break
                for rx, rz in run:
                    seen[rx, rz] = True
                if len(run) < 5:
                    continue
                hx, hz = run[-1]
                hy = int(exposed[hx, hz])
                ceiling_above = bool(full_solid[hy + 1:min(Y, hy + 13), hx, hz].any())
                if not ceiling_above:
                    continue
                if all(_in_boxes(rx, int(exposed[rx, rz]), rz, allow_solid_wedges) for rx, rz in run):
                    continue
                wedge_problem_count += 1
                counts["problems"] += 1
                if len(problems) < 60:
                    problems.append({
                        "kind": "solid_wedge_stair",
                        "pos": [int(run[0][0]), int(exposed[run[0]]), int(run[0][1])],
                        "detail": (f"检测到实心阶梯状斜坡/假楼梯：沿 ({dx},{dz}) 方向连续 {len(run)} 列，实心方块顶面每列升高 1 格"
                                   f"（高度 {exposed[run[0]]}→{hy}），位于顶盖之下。玩家不能把它当楼梯使用；"
                                   "室内通行楼梯请改用 shapes.staircase 重建为带净空的真楼梯；若确为装饰台地/看台/屋顶造型，"
                                   "请将其坐标范围加入 allow_solid_wedges 并在 C7 detail 说明理由"),
                        "run": [[int(rx), int(exposed[rx, rz]), int(rz)] for rx, rz in run],
                    })
    return {
        "stairs_checked": stairs_checked,
        "flights_top": flights_top,
        "width_histogram": {str(k): v for k, v in sorted(width_hist.items())},
        "problems": counts["problems"],
        "warnings": counts["warnings"],
        "samples": problems,
        "warning_samples": warnings,
        "solid_wedges": wedge_problem_count,
    }


def _door_name(state: str) -> str:
    return parse_state(state)[0].rsplit(":", 1)[-1]


def _is_opening_fill(state: str) -> bool:
    """Cells that read as part of a doorway/arch/window opening (air, doors, glazing, bars)."""
    base, _ = parse_state(state)
    name = base.rsplit(":", 1)[-1]
    if name in ("air", "cave_air", "void_air", "water", "glass", "glass_pane", "tinted_glass", "iron_bars"):
        return True
    if name.endswith(("_door", "_trapdoor", "_fence_gate", "_stained_glass", "_stained_glass_pane", "_pane", "_bars")):
        return True
    return False


def entrance_audit(grid, allow=()) -> dict:
    """Entrance scale / prominence / continuity audit (C8).

    For every lower door cluster:
      * small_door_in_large_opening: tiny door(s) placed inside a much larger arch/opening
        (e.g. two small doors under a grand arch) -> make the portal proportional (wide
        double/triple doors or an open archway / portcullis), or fill the arch tympanum.
      * narrow_entrance: door narrower than the corridor behind it (corridor 2..8 wide).
      * hidden_entrance_unmarked: entrance has almost no clear sightline (<3 blocks) and no
        nearby light/banner/sign to make it discoverable.
      * entrance_blocked: no passable cell directly outside the door.
      * door_floating: no solid floor below the door.
    allow: list of (x,y,z) lower door cells to skip.
    """
    prof = _grid_profiles(grid)
    passable = prof["passable"]
    sup_h = prof["support_h"]
    door_mask = prof["door"]
    blocks = grid.blocks
    Y, X, Z = blocks.shape
    allow_set = {(int(a), int(b), int(c)) for a, b, c in (allow or ())}
    problems = []
    problem_count = 0
    entrances = []
    seen = np.zeros((Y, X, Z), dtype=bool)
    doors_checked = 0
    feature = np.array([_is_opening_fill(st) for st in grid.palette], dtype=bool)[blocks]

    def add(kind, pos, detail):
        nonlocal problem_count
        problem_count += 1
        if len(problems) < 50:
            problems.append({"kind": kind, "pos": [int(v) for v in pos], "detail": detail})

    for y0, x0, z0 in np.argwhere(door_mask):
        y0, x0, z0 = int(y0), int(x0), int(z0)
        state0 = grid.palette[int(blocks[y0, x0, z0])]
        _, props0 = parse_state(state0)
        if props0.get("half") != "lower" or (x0, y0, z0) in allow_set:
            continue
        if seen[y0, x0, z0]:
            continue
        # horizontal cluster of lower door cells
        cluster = []
        stack = [(x0, z0)]
        seen[y0, x0, z0] = True
        while stack:
            cx, cz = stack.pop()
            cluster.append((cx, cz))
            for nx, nz in ((cx + 1, cz), (cx - 1, cz), (cx, cz + 1), (cx, cz - 1)):
                if 0 <= nx < X and 0 <= nz < Z and not seen[y0, nx, nz] and door_mask[y0, nx, nz] \
                        and parse_state(grid.palette[int(blocks[y0, nx, nz])])[1].get("half") == "lower":
                    seen[y0, nx, nz] = True
                    stack.append((nx, nz))
        doors_checked += len(cluster)
        xs = [c[0] for c in cluster]
        zs = [c[1] for c in cluster]
        facing = props0.get("facing")
        if facing in ("north", "south"):
            wall_axis = "x"   # opening runs along x; wall plane is z = z0
            along = "x"
        else:
            wall_axis = "z"
            along = "z"
        door_w = (max(xs) - min(xs) + 1) if wall_axis == "x" else (max(zs) - min(zs) + 1)
        door_h = 2
        if door_w >= 5:
            add("door_row_overuse", (x0, y0, z0),
                f"同一个门洞并排塞了 {door_w} 扇单格门：看起来像栅栏/柜门排，观感差。门是可选的——"
                "这种宽大拱门/门廊建议做成敞开的拱门通道（gate=\"open\"）、铁栅/闸门（gate=\"bars\"）"
                "或自定义宽大双开大门；由你根据建筑用途与风格判断要不要门，不要机械地排一排小门")
        cx = sum(xs) / len(xs)
        cz = sum(zs) / len(zs)
        # ---- opening / arch / window feature in the wall plane (air + doors + glazing + bars) ----
        if wall_axis == "x":
            plane = feature[:, :, z0]                      # (Y, X)
            wall_has_solid = np.array([bool((~feature[yy, :, z0]).any()) for yy in range(Y)])
            door_u0, door_u1 = min(xs), max(xs)
            door_center = (door_u0 + door_u1) / 2.0
            lim_u = X
        else:
            plane = feature[:, x0, :]                      # (Y, Z)
            wall_has_solid = np.array([bool((~feature[yy, x0, :]).any()) for yy in range(Y)])
            door_u0, door_u1 = min(zs), max(zs)
            door_center = (door_u0 + door_u1) / 2.0
            lim_u = Z
        window_u = range(max(0, int(door_center) - 8), min(lim_u, int(door_center) + 9))
        window_v = range(max(0, y0 - 1), min(Y, y0 + 13))
        seen2 = set()
        features = []
        for v in window_v:
            if not wall_has_solid[v]:
                continue
            for u in window_u:
                if not plane[v, u] or (u, v) in seen2:
                    continue
                st = [(u, v)]
                seen2.add((u, v))
                cells = []
                while st:
                    cu, cv = st.pop()
                    cells.append((cu, cv))
                    for nu, nv in ((cu + 1, cv), (cu - 1, cv), (cu, cv + 1), (cu, cv - 1)):
                        if nu in window_u and nv in window_v and wall_has_solid[nv] and plane[nv, nu] \
                                and (nu, nv) not in seen2:
                            seen2.add((nu, nv))
                            st.append((nu, nv))
                us = [c[0] for c in cells]
                vs = [c[1] for c in cells]
                features.append({"cells": set(cells), "u0": min(us), "u1": max(us),
                                 "v0": min(vs), "v1": max(vs),
                                 "w": max(us) - min(us) + 1, "h": max(vs) - min(vs) + 1})
        primary = None
        above = []
        for f in features:
            contains_door = any((ux, y0) in f["cells"] for ux in (door_u0, door_u1)) or \
                any((ux, y0 + 1) in f["cells"] for ux in (door_u0, door_u1))
            if contains_door:
                if primary is None or len(f["cells"]) > len(primary["cells"]):
                    primary = f
            elif f["v0"] >= y0 + door_h and f["v0"] <= y0 + door_h + 4 and f["w"] >= door_w + 2 \
                    and f["u1"] >= door_u0 and f["u0"] <= door_u1:
                above.append(f)
        checked = ([primary] if primary else []) + above
        open_w, open_h = (primary["w"], primary["h"]) if primary else (door_w, door_h)
        flagged_large = False
        flagged_align = False
        for f in checked:
            fw, fh = f["w"], f["h"]
            # Narrow doors under a much wider / much taller arch are disproportional.
            # A wide gate that spans the whole opening width may legitimately have a tall
            # open transom/tympanum above it, so height alone only matters when door_w < fw.
            if fw >= door_w + 2 or (fh >= door_h + 2 and door_w < fw):
                if not flagged_large:
                    flagged_large = True
                    open_w, open_h = max(open_w, fw), max(open_h, fh)
                    add("small_door_in_large_opening", (x0, y0, z0),
                        f"门洞 {door_w}x{door_h} 却嵌在 {open_w}x{open_h} 的大拱门/大开口/大拱窗之下（小门大拱，比例失调）："
                        "大门应使用与开口同宽的大门（多扇门/栅栏门/闸门）或直接做成敞开的拱门/门廊，或在上部用窗棂/拱心石/雕饰/彩窗填充；"
                        "不要让小门显得比例失调")
            fcenter = (f["u0"] + f["u1"]) / 2.0
            if abs(fcenter - door_center) > 0.75 and not flagged_align:
                flagged_align = True
                add("door_misaligned_with_opening", (x0, y0, z0),
                    f"门洞中心 {door_center:.1f} 与所在拱门/大开口/拱窗中心 {fcenter:.1f} 偏移 {abs(fcenter - door_center):.1f} 格："
                    "门应与拱门/门廊/立面中轴对齐（居中），不要偏在一边；用 shapes.grand_entrance(center=...) 或先算好中心再放门")
        # ---- corridor width on both sides ----
        corridor_widths = []
        for n in (1, -1):
            for dist in (2, 3):
                if wall_axis == "x":
                    zz = z0 + n * dist
                    if not (0 <= zz < Z):
                        continue
                    cxs = int(round(cx))
                    def pass_at(u):
                        return (0 <= u < X and bool(passable[y0, u, zz]) and (y0 + 1 >= Y or bool(passable[y0 + 1, u, zz])))
                    if not pass_at(cxs):
                        continue
                    l = cxs
                    while pass_at(l - 1): l -= 1
                    r = cxs
                    while pass_at(r + 1): r += 1
                else:
                    xx = x0 + n * dist
                    if not (0 <= xx < X):
                        continue
                    czs = int(round(cz))
                    def pass_at(u):
                        return (0 <= u < Z and bool(passable[y0, xx, u]) and (y0 + 1 >= Y or bool(passable[y0 + 1, xx, u])))
                    if not pass_at(czs):
                        continue
                    l = czs
                    while pass_at(l - 1): l -= 1
                    r = czs
                    while pass_at(r + 1): r += 1
                w = r - l + 1
                if 1 <= w <= 8:
                    corridor_widths.append(w)
        corridor_w = max(corridor_widths) if corridor_widths else door_w
        if corridor_widths and door_w < corridor_w - 1:
            add("narrow_entrance", (x0, y0, z0),
                f"走廊/通道宽约 {corridor_w} 格，入口却只有 {door_w} 格宽（瓶颈入口）：入口净宽应与走廊匹配（建议 ≥ 走廊宽度-1，公共入口 ≥3 格宽或做大门/敞开门廊）")
        # ---- door floor ----
        floor_ok = True
        for cx_, cz_ in cluster:
            if y0 == 0 or not (float(sup_h[y0 - 1, cx_, cz_]) > 0):
                floor_ok = False
        if not floor_ok:
            add("door_floating", (x0, y0, z0), "门下方没有实体地板支撑（门悬空或门槛缺失）")
        # ---- visibility / prominence ----
        vis_sides = []
        for n in (1, -1):
            steps = 0
            for dist in range(1, 9):
                if wall_axis == "x":
                    zz = z0 + n * dist
                    ok = (0 <= zz < Z and bool(passable[y0, int(round(cx)), zz])
                          and (y0 + 1 >= Y or bool(passable[y0 + 1, int(round(cx)), zz])))
                else:
                    xx = x0 + n * dist
                    ok = (0 <= xx < X and bool(passable[y0, xx, int(round(cz))])
                          and (y0 + 1 >= Y or bool(passable[y0 + 1, xx, int(round(cz))])))
                if not ok:
                    break
                steps += 1
            vis_sides.append(steps)
        vis = min(vis_sides) if vis_sides else 0
        if vis == 0:
            add("entrance_blocked", (x0, y0, z0), "门前/门后紧贴处没有可通行空间（入口被堵）")
        hidden = vis < 3
        marker_found = False
        if hidden:
            for yy in range(max(0, y0 - 1), min(Y, y0 + 3)):
                for xx in range(max(0, min(xs) - 3), min(X, max(xs) + 4)):
                    for zz in range(max(0, min(zs) - 3), min(Z, max(zs) + 4)):
                        st = grid.palette[int(blocks[yy, xx, zz])]
                        nm = parse_state(st)[0].rsplit(":", 1)[-1]
                        if nm in _LIGHT_NAMES or nm.endswith(("_lantern", "_torch", "_candle", "_banner", "_sign", "_bulb")):
                            marker_found = True
                            break
                    if marker_found: break
                if marker_found: break
            if not marker_found:
                add("hidden_entrance_unmarked", (x0, y0, z0),
                    f"入口藏在拐角/凹处（正前方直线可视距离仅 {vis} 格）且附近没有灯/灯笼/火把/旗帜/告示牌等标识："
                    "角落入口可以保留，但请加宽入口、做门廊/台阶、并在门两侧加灯、旗帜或招牌，让主入口显眼易找")
        entrances.append({
            "door": [x0, y0, z0], "width": door_w, "height": door_h,
            "opening": [open_w, open_h], "corridor_width": corridor_w,
            "visibility": vis, "hidden": hidden, "marked": marker_found or not hidden,
        })
    return {
        "doors_checked": doors_checked,
        "clusters": len(entrances),
        "problems": problem_count,
        "samples": problems,
        "entrances": entrances,
    }


def design_metrics(grid) -> dict:
    """Objective variety/detail metrics supporting the E8 aesthetic rubric."""
    counts = base_counts(grid)
    def total(pred):
        return sum(v for k, v in counts.items() if pred(k.rsplit(":", 1)[-1]))
    lights = sum(v for k, v in counts.items() if k.rsplit(":", 1)[-1] in _LIGHT_NAMES
                 or k.rsplit(":", 1)[-1].endswith(("_lantern", "_torch", "_candle", "_bulb")))
    return {
        "non_air": int((grid.blocks != 0).sum()),
        "palette_states": len(grid.palette),
        "distinct_base_blocks": len(counts),
        "stairs_blocks": total(lambda n: n.endswith("_stairs")),
        "slabs": total(lambda n: n.endswith("_slab")),
        "walls": total(lambda n: n.endswith("_wall")),
        "fences_panes_bars": total(lambda n: n.endswith(("_fence", "_fence_gate", "_pane", "_bars")) or n == "iron_bars"),
        "doors": total(lambda n: n.endswith("_door")),
        "trapdoors": total(lambda n: n.endswith("_trapdoor")),
        "glass": total(lambda n: n.endswith(("glass", "_pane"))),
        "light_blocks": lights,
        "plants": total(lambda n: n in _NON_COLLIDING and n not in ("air", "cave_air", "void_air", "water", "bubble_column")
                        or n.endswith(("_leaves", "_sapling", "_tulip", "_flower", "_grass", "_fern", "_mushroom", "_coral"))),
        "fluids": total(lambda n: n in ("water", "lava", "bubble_column")),
    }


def _fill_holes_2d(mask: np.ndarray) -> np.ndarray:
    """Fill enclosed holes in a 2-D boolean mask (4-connectivity)."""
    try:
        from scipy import ndimage
        return ndimage.binary_fill_holes(mask)
    except Exception:  # noqa: BLE001
        from collections import deque
        h, w = mask.shape
        pad = np.zeros((h + 2, w + 2), dtype=bool)
        pad[1:-1, 1:-1] = mask
        outside = np.zeros_like(pad)
        dq = deque([(0, 0)])
        outside[0, 0] = True
        while dq:
            y, x = dq.popleft()
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < h + 2 and 0 <= nx < w + 2 and not pad[ny, nx] and not outside[ny, nx]:
                    outside[ny, nx] = True
                    dq.append((ny, nx))
        return ~outside[1:-1, 1:-1]


def _resample_mask(mask: np.ndarray, n: int = 12) -> np.ndarray:
    h, w = mask.shape
    out = np.zeros((n, n), dtype=bool)
    for i in range(n):
        sy = min(h - 1, int((i + 0.5) * h / n))
        for j in range(n):
            sx = min(w - 1, int((j + 0.5) * w / n))
            out[i, j] = bool(mask[sy, sx])
    return out


def _binary_opening(mask: np.ndarray, r: int) -> np.ndarray:
    """2-D morphological opening with a (2r+1) square structuring element (erode then dilate).

    Strips narrow protrusions / corner towers / bay windows from a footprint mask while
    keeping the main body shape (a rectangle stays a smaller rectangle, L/U/T/cross shapes
    keep their shape class).
    """
    if r <= 0:
        return mask.copy()
    try:
        from scipy import ndimage
        st = np.ones((2 * r + 1, 2 * r + 1), dtype=bool)
        return ndimage.binary_opening(mask, structure=st)
    except Exception:  # noqa: BLE001 - numpy fallback
        h, w = mask.shape

        def shift(a: np.ndarray, dy: int, dx: int, fill: bool) -> np.ndarray:
            out = np.full_like(a, fill)
            ys0, ys1 = max(0, dy), min(h, h + dy)
            xs0, xs1 = max(0, dx), min(w, w + dx)
            if ys0 < ys1 and xs0 < xs1:
                out[ys0:ys1, xs0:xs1] = a[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
            return out

        er = mask.copy()
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                er &= shift(mask, dy, dx, False)
        if not er.any():
            return np.zeros_like(mask)
        di = np.zeros_like(mask)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                di |= shift(er, dy, dx, False)
        return di


def _largest_component_2d(mask: np.ndarray) -> np.ndarray:
    """Largest 4-connected component of a 2-D boolean mask (pure python BFS)."""
    from collections import deque
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    best = []
    for z in range(h):
        for x in range(w):
            if not mask[z, x] or seen[z, x]:
                continue
            dq = deque([(z, x)])
            seen[z, x] = True
            comp = []
            while dq:
                cz, cx = dq.popleft()
                comp.append((cz, cx))
                for nz, nx in ((cz + 1, cx), (cz - 1, cx), (cz, cx + 1), (cz, cx - 1)):
                    if 0 <= nz < h and 0 <= nx < w and mask[nz, nx] and not seen[nz, nx]:
                        seen[nz, nx] = True
                        dq.append((nz, nx))
            if len(comp) > len(best):
                best = comp
    out = np.zeros_like(mask, dtype=bool)
    for cz, cx in best:
        out[cz, cx] = True
    return out


def building_audit(grid, buildings) -> dict:
    """E9 deterministic massing/shape audit: boxy footprints, flat facades, clone shapes.

    `buildings`: dict {name: (x0, x1, y0, y1, z0, z1)} or list of dicts
    {"name": str, "box": (x0, x1, y0, y1, z0, z1), "footprint_y": (lo, hi) | int (optional)}.
    Register every MAIN building; bbox should tightly wrap that building (x0..x1, z0..z1
    its footprint extent; y0 its lowest own block such as foundation/floor, NOT surrounding
    terrain/plazas). Footprint is the union of non-air columns inside the box (or within
    footprint_y), with enclosed holes filled, so a wall ring of a cross/L/U/circle building
    reads as that shape. Metrics per building:
      * rect_ratio = footprint_area / axis_aligned_bbox_area
      * corners = how many of the 4 bbox corners the footprint occupies (0..4)
      * boxy_footprint = (rect_ratio >= 0.90 and corners >= 3) or rect_ratio >= 0.95
        (pure rectangle / nearly full rectangle -> "方盒子")
      * boxy_core: morphological opening (erode+dilate with square radius r ~= 18% of the
        shorter bbox side, capped 2..12) strips narrow appendages (corner towers, bay windows,
        small porches). If the remaining core mass is still a near-rectangle -> boxy_core.
        This catches "rectangular main block + decorative corner towers" gaming.
      * facade_depth = max over N/S/E/W sides of the middle-60% (20%..80%) outer-wall
        coordinate range within the 20%-80% height band; corner towers/end caps cannot
        inflate a flat wall. flat_facade if facade_depth < 2.
      * pairwise normalized-footprint IoU (12x12) -> repetitive_building_shape if >= 0.90
    Thresholds: boxy_buildings == 0, flat_facade_buildings == 0, repetitive_pairs == 0,
    and at least one registered building. ok == (problems == 0).
    """
    Y, X, Z = grid.blocks.shape
    items = []
    if isinstance(buildings, dict):
        for nm, box in buildings.items():
            items.append({"name": str(nm), "box": box})
    elif isinstance(buildings, list):
        for it in buildings:
            if isinstance(it, dict) and "box" in it:
                items.append(dict(it))
    problems = []
    problem_count = 0
    records = []

    def add(kind, detail, **extra):
        nonlocal problem_count
        problem_count += 1
        if len(problems) < 50:
            entry = {"kind": kind, "detail": detail}
            entry.update(extra)
            problems.append(entry)

    if not items:
        add("no_buildings_registered",
            "未登记任何主建筑：请调用 building_audit(g, {'主殿': (x0,x1,y0,y1,z0,z1), ...}) 登记每栋主要建筑，"
            "才能做方盒度/立面进深/重复度硬审计（小棚屋等附属建筑可不登记）")
        return {"ok": False, "main_buildings": 0, "non_rect_buildings": 0, "boxy_buildings": 0,
                "flat_facade_buildings": 0, "repetitive_pairs": 0, "problems": problem_count,
                "samples": problems, "buildings": [], "pairs": []}
    for it in items:
        name = str(it.get("name", "?"))
        box = it.get("box")
        if not box or len(box) != 6:
            add("invalid_building_box", f"{name}: box 必须是 (x0,x1,y0,y1,z0,z1)", building=name)
            continue
        bx0, bx1, by0, by1, bz0, bz1 = (int(v) for v in box)
        x0, x1 = sorted((max(0, bx0), min(X - 1, bx1)))
        y0, y1 = sorted((max(0, by0), min(Y - 1, by1)))
        z0, z1 = sorted((max(0, bz0), min(Z - 1, bz1)))
        if x0 > x1 or y0 > y1 or z0 > z1:
            add("invalid_building_box", f"{name}: box 超出网格范围或为空", building=name)
            continue
        fy = it.get("footprint_y")
        if fy is None:
            f_lo, f_hi = y0, y1
        elif isinstance(fy, (list, tuple)):
            f_lo, f_hi = sorted((max(y0, int(fy[0])), min(y1, int(fy[1]))))
        else:
            f_lo = f_hi = max(y0, min(y1, int(fy)))
        sub = grid.blocks[y0:y1 + 1, x0:x1 + 1, z0:z1 + 1] != 0
        fsub = grid.blocks[f_lo:f_hi + 1, x0:x1 + 1, z0:z1 + 1] != 0
        cols_all = fsub.any(axis=0)                 # (X, Z)
        # Isolate the building itself: ignore surrounding trees/lamps/paths captured by the bbox.
        cols = _largest_component_2d(cols_all)
        if not cols.any():
            add("empty_building", f"{name}: 登记范围内没有方块", building=name)
            continue
        filled = _fill_holes_2d(cols)
        xs = np.flatnonzero(filled.any(axis=1))
        zs = np.flatnonzero(filled.any(axis=0))
        fx0, fx1 = int(xs[0]), int(xs[-1])
        fz0, fz1 = int(zs[0]), int(zs[-1])
        area = int(filled.sum())
        bbox_area = (fx1 - fx0 + 1) * (fz1 - fz0 + 1)
        rect_ratio = round(area / float(bbox_area), 4) if bbox_area else 0.0
        corners_set = {(fx0, fz0), (fx1, fz0), (fx0, fz1), (fx1, fz1)}
        corners = sum(1 for cx, cz in corners_set if filled[cx, cz])
        boxy_raw = area >= 16 and ((rect_ratio >= 0.90 and corners >= 3) or rect_ratio >= 0.97)
        # ---- core mass: morphological opening strips narrow appendages (corner towers, bays, porches) ----
        bw, bd = fx1 - fx0 + 1, fz1 - fz0 + 1
        r0 = min(12, max(3, int(round(min(bw, bd) * 0.18))))
        core = filled
        core_r = 0
        for r in range(r0, 1, -1):
            cand = _binary_opening(filled, r)
            if cand.any() and int(cand.sum()) >= 0.25 * area:
                core = cand
                core_r = r
                break
        cxs = np.flatnonzero(core.any(axis=1))
        czs = np.flatnonzero(core.any(axis=0))
        if cxs.size and czs.size:
            cfx0, cfx1, cfz0, cfz1 = int(cxs[0]), int(cxs[-1]), int(czs[0]), int(czs[-1])
            core_area = int(core.sum())
            core_bbox = (cfx1 - cfx0 + 1) * (cfz1 - cfz0 + 1)
            core_ratio = round(core_area / float(core_bbox), 4) if core_bbox else 0.0
            core_corners = sum(1 for cx, cz in {(cfx0, cfz0), (cfx1, cfz0), (cfx0, cfz1), (cfx1, cfz1)} if core[cx, cz])
            core_boxy = core_area >= 16 and ((core_ratio >= 0.95 and core_corners >= 3) or core_ratio >= 0.985)
        else:
            core_area = 0; core_ratio = 0.0; core_corners = 0; core_boxy = False
        boxy = bool(boxy_raw or core_boxy)
        # facade depth: outermost wall coordinate range along each side in the 20%..80% height band
        h = y1 - y0 + 1
        band_lo = y0 + max(1, int(h * 0.2))
        band_hi = y0 + max(2, int(h * 0.8))
        band = grid.blocks[band_lo:min(y1, band_hi) + 1, x0:x1 + 1, z0:z1 + 1] != 0
        if band.shape[0] == 0:
            band = sub
        occ2 = band.any(axis=0)                     # (X, Z)
        # Facade relief: per side, measure the middle 60% of the wall (20%..80% along the side)
        # so corner towers/end caps cannot inflate the depth of an otherwise flat wall.
        # Also measure the longest contiguous run of an identical outer-wall coordinate over
        # the whole side (in blocks): >=40 blocks of uninterrupted flat wall plane reads as a
        # massive "box wall" (normal L/U wing walls are typically 18-26 blocks).
        depths = []           # [east, west, south, north] middle-60% outer-coordinate range
        flat_runs = []        # longest equal-coordinate run length (in blocks) per side

        def side_stats(values):
            if not values:
                return 0, 0
            n = len(values)
            lo, hi = int(n * 0.2), max(int(n * 0.2) + 1, int(round(n * 0.8)))
            seg = values[lo:hi]
            if len(seg) < 2:
                seg = values
            best_run = 1
            cur = 1
            for a, b in zip(values, values[1:]):
                if a == b:
                    cur += 1
                    best_run = max(best_run, cur)
                else:
                    cur = 1
            return max(seg) - min(seg), best_run
        for direction in (1, -1):  # east, west
            outer = []
            for zz in range(fz0, fz1 + 1):
                col = np.flatnonzero(occ2[:, zz])
                if col.size:
                    outer.append(int(col[-1]) if direction > 0 else int(col[0]))
            d, fr = side_stats(outer)
            depths.append(d)
            flat_runs.append(fr)
        for direction in (1, -1):  # south, north
            outer = []
            for xx in range(fx0, fx1 + 1):
                row = np.flatnonzero(occ2[xx, :])
                if row.size:
                    outer.append(int(row[-1]) if direction > 0 else int(row[0]))
            d, fr = side_stats(outer)
            depths.append(d)
            flat_runs.append(fr)
        facade_depth = max(depths) if depths else 0
        facade_sides_deep = sum(1 for d in depths if d >= 2)
        flat_wall_run = int(max(flat_runs)) if flat_runs else 0
        flat_facade = facade_depth < 2
        flat_wall = flat_wall_run >= 40
        # roof height range over footprint columns
        top_y = []
        for xx in range(fx0, fx1 + 1):
            for zz in range(fz0, fz1 + 1):
                if filled[xx, zz]:
                    ys = np.flatnonzero(sub[:, xx, zz])
                    if ys.size:
                        top_y.append(int(ys[-1]))
        roof_range = (max(top_y) - min(top_y)) if top_y else 0
        rec = {
            "name": name, "box": [x0, x1, y0, y1, z0, z1],
            "footprint_area": area, "bbox_area": bbox_area,
            "rect_ratio": rect_ratio, "corners": corners, "boxy": bool(boxy),
            "core_radius": core_r, "core_area": core_area, "core_rect_ratio": core_ratio,
            "core_corners": core_corners, "core_boxy": bool(core_boxy),
            "facade_depth": int(facade_depth), "facade_depths": [int(d) for d in depths],
            "facade_sides_deep": int(facade_sides_deep), "flat_wall_run": flat_wall_run,
            "flat_facade": bool(flat_facade), "flat_wall": bool(flat_wall),
            "height": int(h), "roof_height_range": int(roof_range),
        }
        # normalized footprint for similarity
        crop = filled[fx0:fx1 + 1, fz0:fz1 + 1]
        rec["_norm"] = _resample_mask(crop, 12)
        records.append(rec)
        if boxy_raw:
            add("boxy_footprint",
                f"主建筑「{name}」平面近似纯矩形/方盒（footprint {area} 格，矩形度 {rect_ratio:.2f}，bbox 四角占用 {corners}/4）："
                "请改为 L/U/T/十字/八角/切角/圆弧平面，或增加真实的角塔、凸窗、门廊、半圆后殿、翼楼等凸出体量，不要只是长方体+坡顶",
                building=name, rect_ratio=rect_ratio, corners=corners)
        elif core_boxy:
            add("boxy_core",
                f"主建筑「{name}」核心体量仍是长方体：去掉窄小附属后（形态学开运算 r={core_r}），核心 footprint 仍近似纯矩形"
                f"（core_rect_ratio={core_ratio:.2f}，core 四角占用 {core_corners}/4，核心 {core_area}/{area} 格）。"
                "只在角上加圆塔/凸窗/门廊并不能改变“方盒主体”——主体本身必须改成 L/U/T/十字/八角/切角/圆弧/翼楼式平面，"
                "并让屋顶/体量组合随之变化",
                building=name, core_rect_ratio=core_ratio, core_corners=core_corners, core_radius=core_r)
        if flat_facade:
            add("flat_facade",
                f"主建筑「{name}」立面进深仅 {facade_depth} 格（<2，四面中段进深 {depths}）：墙面对外几乎没有凹凸；"
                "请加 2–3 格进深的壁柱/扶壁、腰线檐口、窗框窗台、凸窗、门廊、阳台或退台，用 shapes.bay_window/stepped_terrace 等",
                building=name, facade_depth=int(facade_depth))
        if flat_wall:
            add("flat_wall",
                f"主建筑「{name}」存在超长连续平墙（四面最长连续同一外缘坐标为 {flat_runs} 格，最大 {flat_wall_run} 格 ≥ 40 格）："
                "大面积无凹凸白墙是“方盒感”的主要来源；请沿墙做有节奏的 2–3 格进深处理——壁柱/扶壁/半木构架/凸窗/门廊/阳台/壁龛/窗框窗台，"
                "每隔 4–6 格打破平墙，或把部分墙体退进做外廊/露台/退台",
                building=name, flat_wall_run=flat_wall_run)
    pairs = []
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            a, b = records[i], records[j]
            inter = int((a["_norm"] & b["_norm"]).sum())
            union = int((a["_norm"] | b["_norm"]).sum())
            iou = round(inter / float(union), 4) if union else 0.0
            if iou >= 0.90 and a["footprint_area"] >= 16 and b["footprint_area"] >= 16:
                pairs.append({"a": a["name"], "b": b["name"], "iou": iou})
                add("repetitive_building_shape",
                    f"主建筑「{a['name']}」与「{b['name']}」平面形状高度相似（归一化 footprint IoU={iou:.2f} ≥ 0.90）："
                    "像是同一方盒模板复制；请改用不同平面形态/比例/翼楼组合/屋顶形式，至少让相邻建筑有明显区别",
                    a=a["name"], b=b["name"], iou=iou)
    for rec in records:
        rec.pop("_norm", None)
    boxy_count = sum(1 for r in records if r["boxy"])
    flat_count = sum(1 for r in records if r["flat_facade"] or r.get("flat_wall"))
    return {
        "ok": problem_count == 0 and len(records) > 0,
        "main_buildings": len(records),
        "non_rect_buildings": len(records) - boxy_count,
        "boxy_buildings": boxy_count,
        "flat_facade_buildings": flat_count,
        "repetitive_pairs": len(pairs),
        "problems": problem_count,
        "samples": problems,
        "buildings": records,
        "pairs": pairs,
    }


def building_density_audit(grid, buildings, *, ground_y: int | None = None, allowed_mask=None,
                           target_built_ratio: float = 0.30, area_per_building: int = 12000) -> dict:
    """E10 building density/count audit: use the buildable land for BUILDINGS, not just lawns.

    `buildings`: same registry format as building_audit (dict name->box or list of dicts).
    Land is measured as the set of occupied columns (columns with any non-air block: island
    footprint / terrain footprint, so hilly or floating islands work without picking a Y layer).
    `allowed_mask`: optional bool (X,Z) mask restricting to the user-approved buildable area
      (e.g. ring bands only); default = all occupied columns.
    `ground_y`: accepted for backward compatibility / reporting only (land uses all columns).
    Targets (within the allowed/user-approved area only):
      * built_ratio = union of registered building footprints / allowed land area >= 0.30
        (recommended >= 0.40) — buildings should occupy a substantial part of the land, not
        just scattered pavilions among lawns/plazas/trees;
      * building_count >= min_buildings, where min_buildings = 1 for tiny sites (<4000 land
        columns) else max(3, round(land_area / area_per_building)) (about one main building
        per 12,000 land columns).
    Returns {ok, problems, ground_y, land_area, built_area, built_ratio, building_count,
             min_buildings, target_built_ratio, shortfall_area, missing_buildings,
             density_per_10k, samples}.
    """
    Y, X, Z = grid.blocks.shape
    occ = grid.blocks != 0
    if ground_y is None:
        ground_y = int(np.argmax(occ.sum(axis=(1, 2))))
    ground_y = int(ground_y)
    occupied_cols = occ.any(axis=0)
    if allowed_mask is not None:
        allowed = np.asarray(allowed_mask, dtype=bool)
        if allowed.shape != (X, Z):
            raise ValueError("allowed_mask must have shape (X, Z)")
        # A supplied site is a design constraint: empty plots must still count.
    else:
        allowed = occupied_cols
    land_area = int(allowed.sum())
    items = []
    if isinstance(buildings, dict):
        for nm, box in buildings.items():
            items.append({"name": str(nm), "box": box})
    elif isinstance(buildings, list):
        for it in buildings:
            if isinstance(it, dict) and "box" in it:
                items.append(dict(it))
    built_mask = np.zeros((X, Z), dtype=bool)
    building_count = 0
    registered = set()
    for it in items:
        box = it.get("box")
        if not box or len(box) != 6:
            continue
        bx0, bx1, by0, by1, bz0, bz1 = (int(v) for v in box)
        x0, x1 = sorted((max(0, bx0), min(X - 1, bx1)))
        y0, y1 = sorted((max(0, by0), min(Y - 1, by1)))
        z0, z1 = sorted((max(0, bz0), min(Z - 1, bz1)))
        if x0 > x1 or y0 > y1 or z0 > z1:
            continue
        fy = it.get("footprint_y")
        if fy is None:
            f_lo, f_hi = y0, y1
        elif isinstance(fy, (list, tuple)):
            f_lo, f_hi = sorted((max(y0, int(fy[0])), min(y1, int(fy[1]))))
        else:
            f_lo = f_hi = max(y0, min(y1, int(fy)))
        cols = (grid.blocks[f_lo:f_hi + 1, x0:x1 + 1, z0:z1 + 1] != 0).any(axis=0)
        cols = _largest_component_2d(cols)
        if not cols.any():
            continue
        filled = _fill_holes_2d(cols)
        xs = np.flatnonzero(filled.any(axis=1))
        zs = np.flatnonzero(filled.any(axis=0))
        fx0, fx1, fz0, fz1 = int(xs[0]), int(xs[-1]), int(zs[0]), int(zs[-1])
        sub = filled[fx0:fx1 + 1, fz0:fz1 + 1]
        target = built_mask[x0 + fx0:x0 + fx1 + 1, z0 + fz0:z0 + fz1 + 1]
        ident = (x0 + fx0, z0 + fz0, sub.shape, np.packbits(sub).tobytes())
        fit = allowed[x0 + fx0:x0 + fx1 + 1, z0 + fz0:z0 + fz1 + 1]
        if ident not in registered and np.any(sub & fit):
            building_count += 1
            registered.add(ident)
        target |= sub
    built_area = int((built_mask & allowed).sum())
    if land_area < 4000:
        min_buildings = 1
    else:
        min_buildings = max(3, int(round(land_area / float(area_per_building))))
    built_ratio = round(built_area / float(land_area), 4) if land_area else 0.0
    shortfall = max(0, int(np.ceil(target_built_ratio * land_area)) - built_area)
    missing_buildings = max(0, min_buildings - building_count)
    density_per_10k = round(building_count / (land_area / 10000.0), 2) if land_area else 0.0
    ok = land_area > 0 and shortfall == 0 and building_count >= min_buildings
    samples = []
    if land_area <= 0:
        samples.append({"kind": "no_land", "detail": "未找到可建陆地/允许区域：请检查 ground_y 或 allowed_mask"})
    if shortfall:
        samples.append({"kind": "buildings_too_sparse",
                        "detail": (f"建筑占地率仅 {built_ratio:.1%}（建筑 footprint {built_area} 格 / 可建陆地 {land_area} 格），"
                                   f"低于目标 {target_built_ratio:.0%}：在用户设想允许范围内继续增加建筑体量（至少还需约 {shortfall} 格建筑 footprint）——"
                                   "配楼、殿堂、学院、工坊、仓房、民居、塔楼、门楼、亭阁、天文台、图书馆、商店、码头仓等，"
                                   "不要只用草坪/广场/树木填满空地")})
    if building_count < min_buildings:
        samples.append({"kind": "too_few_buildings",
                        "detail": (f"登记主建筑只有 {building_count} 栋，按可建陆地 {land_area} 格应至少 {min_buildings} 栋"
                                   f"（约每 {area_per_building} 格陆地 1 栋主建筑）：在用户设想允许范围内多布置几栋不同功能/形态的真实建筑，"
                                   "形成完整聚落/学院/城镇，而不是几栋大房子配大片园林")})
    return {
        "ok": bool(ok),
        "problems": len(samples),
        "ground_y": ground_y,
        "land_area": land_area,
        "built_area": built_area,
        "built_ratio": built_ratio,
        "target_built_ratio": target_built_ratio,
        "shortfall_area": shortfall,
        "building_count": building_count,
        "min_buildings": min_buildings,
        "missing_buildings": missing_buildings,
        "density_per_10k": density_per_10k,
        "samples": samples,
    }


AESTHETIC_DIMENSIONS = {
    "silhouette": "轮廓与天际线：主次高点、收分、起伏，不是平顶方盒",
    "massing": "体量组合：翼楼/退台/角楼/门廊/庭院，主次分明，不是单一方盒",
    "facade_depth": "立面进深与线脚：勒脚、壁柱、腰线、檐口、窗框窗台，至少 2-3 格凹凸层次",
    "roof_artistry": "屋顶艺术：弧线坡顶/穹顶/锥顶/老虎窗/尖塔/重檐等 ≥2 种形式且比例协调",
    "material_color": "材质与配色：基调+点缀，深浅冷暖有层次且不杂乱",
    "window_rhythm": "窗与装饰母题：拱窗/玫瑰窗/圆窗/窗花/壁龛等有节奏，不整面复制粘贴同款方窗",
    "interior_richness": "室内陈设：按功能布置家具/灯具/织物/植物/器物，有生活感与主题",
    "site_integration": "场地融合：顺应环带/地形，台地/挡土墙/台阶/坡道/露台/花坛/绿化衔接，无孤立方盒平台",
    "circulation_clarity": "通行合理性：真楼梯可走且有净空/平台，门与拱门比例协调，入口显眼、走廊连续（由 C6/C7/C8 支撑）",
    "originality_detail": "原创与细节密度：统一母题、重点部位细节丰富、有独特设计记忆点、不照搬",
}


def aesthetic_rubric(grid, scores: dict, evidence: dict, *, building_report: dict | None = None,
                     min_score: int = 3, min_average: float = 4.0) -> dict:
    """E8 aesthetic rubric: 10 dimensions scored 1..5 with concrete evidence, cross-checked
    against the deterministic E9 building_report from building_audit().

    Pass requires:
      * every dimension scored & evidenced, min >= min_score, average >= min_average;
      * building_report provided and objective_ok: main_buildings > 0, boxy_buildings == 0,
        flat_facade_buildings == 0, repetitive_pairs == 0;
      * no contradictions between self-scores and objective metrics (e.g. claiming massing 5
        while boxy_buildings > 0 is rejected).
    """
    scores_out = {}
    invalid = []
    missing = []
    for dim in AESTHETIC_DIMENSIONS:
        sc = scores.get(dim) if isinstance(scores, dict) else None
        ev = evidence.get(dim) if isinstance(evidence, dict) else None
        if sc is None or ev is None or not str(ev).strip():
            missing.append(dim)
            continue
        try:
            sc_int = int(sc)
            if sc_int < 1 or sc_int > 5:
                raise ValueError
        except (TypeError, ValueError):
            invalid.append(dim)
            continue
        scores_out[dim] = sc_int
    vals = list(scores_out.values())
    average = round(sum(vals) / len(vals), 2) if vals else 0.0
    minimum = min(vals) if vals else 0
    objective_ok = False
    inconsistencies = []
    if isinstance(building_report, dict):
        objective = {
            "ok": bool(building_report.get("ok")),
            "main_buildings": int(building_report.get("main_buildings", 0)),
            "non_rect_buildings": int(building_report.get("non_rect_buildings", 0)),
            "boxy_buildings": int(building_report.get("boxy_buildings", 0)),
            "flat_facade_buildings": int(building_report.get("flat_facade_buildings", 0)),
            "repetitive_pairs": int(building_report.get("repetitive_pairs", 0)),
            "buildings": [
                {"name": b.get("name"), "rect_ratio": b.get("rect_ratio"), "corners": b.get("corners"),
                 "boxy": b.get("boxy"), "facade_depth": b.get("facade_depth"),
                 "flat_facade": b.get("flat_facade")}
                for b in building_report.get("buildings", []) if isinstance(b, dict)
            ],
        }
        objective_ok = (objective["ok"] and objective["main_buildings"] > 0
                        and objective["boxy_buildings"] == 0
                        and objective["flat_facade_buildings"] == 0
                        and objective["repetitive_pairs"] == 0)
        if objective["boxy_buildings"] > 0:
            if scores_out.get("massing", 0) >= 4:
                inconsistencies.append("objective boxy_buildings>0 但 massing 自评>=4")
            if scores_out.get("silhouette", 0) >= 4:
                inconsistencies.append("objective boxy_buildings>0 但 silhouette 自评>=4")
        if objective["flat_facade_buildings"] > 0 and scores_out.get("facade_depth", 0) >= 4:
            inconsistencies.append("objective flat_facade_buildings>0 但 facade_depth 自评>=4")
        if objective["repetitive_pairs"] > 0 and scores_out.get("originality_detail", 0) >= 4:
            inconsistencies.append("objective repetitive_pairs>0 但 originality_detail 自评>=4")
    else:
        objective = {"ok": False, "missing": True}
        inconsistencies.append("缺少 building_report：必须传入 building_audit(g, buildings) 结果做客观交叉核对")
    ok = (not missing) and (not invalid) and len(vals) == len(AESTHETIC_DIMENSIONS) \
        and minimum >= min_score and average >= min_average and objective_ok and not inconsistencies
    return {
        "ok": ok,
        "scores": scores_out,
        "evidence": {k: str(v) for k, v in (evidence or {}).items() if k in AESTHETIC_DIMENSIONS},
        "average": average,
        "min_score": minimum,
        "min_score_required": min_score,
        "min_average": min_average,
        "missing": missing,
        "invalid": invalid,
        "objective": objective,
        "objective_ok": objective_ok,
        "inconsistencies": inconsistencies,
        "dimensions": AESTHETIC_DIMENSIONS,
        "design_metrics": design_metrics(grid),
    }
