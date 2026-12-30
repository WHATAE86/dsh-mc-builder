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
