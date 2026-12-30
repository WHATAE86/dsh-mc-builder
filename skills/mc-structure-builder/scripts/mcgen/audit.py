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
