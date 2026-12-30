"""Voxel Grid: a small numpy-backed block grid with palette management."""
from __future__ import annotations

import numpy as np

AIR = "minecraft:air"


def parse_state(state: str):
    """'water[level=0]' -> ('minecraft:water', {'level': '0'})."""
    s = state.strip()
    if not s:
        raise ValueError("empty block state")
    props = {}
    if "[" in s:
        if not s.endswith("]"):
            raise ValueError(f"malformed block state: {state!r}")
        base, rest = s[:-1].split("[", 1)
        for item in rest.split(","):
            item = item.strip()
            if not item:
                continue
            k, sep, v = item.partition("=")
            if not sep or not k.strip():
                raise ValueError(f"malformed block state property in {state!r}")
            props[k.strip()] = v.strip()
    else:
        base = s
    base = base.strip()
    if ":" not in base:
        base = "minecraft:" + base
    return base, props


def canonical_state(state: str) -> str:
    base, props = parse_state(state)
    if props:
        return base + "[" + ",".join(f"{k}={props[k]}" for k in sorted(props)) + "]"
    return base


class Grid:
    """Block grid with shape (Y, X, Z); y=0 is the bottom layer.

    Coordinates are inclusive everywhere; `fill` takes (x0, x1, y0, y1, z0, z1, state).
    """

    def __init__(self, size_x: int, size_y: int, size_z: int, palette=None):
        self.X, self.Y, self.Z = int(size_x), int(size_y), int(size_z)
        if min(self.X, self.Y, self.Z) <= 0:
            raise ValueError("grid dimensions must be positive")
        self.palette: list[str] = []
        self._index: dict[str, int] = {}
        states = list(palette) if palette else [AIR]
        if canonical_state(states[0]) != AIR:
            raise ValueError("palette[0] must be minecraft:air")
        for s in states:
            self._add(s)
        self.blocks = np.zeros((self.Y, self.X, self.Z), dtype=np.uint16)

    # ------------------------------------------------------------------ palette
    def _add(self, state: str) -> int:
        cs = canonical_state(state)
        idx = self._index.get(cs)
        if idx is not None:
            return idx
        if len(self.palette) >= 65535:
            raise ValueError("palette exceeds 65535 states")
        idx = len(self.palette)
        self.palette.append(cs)
        self._index[cs] = idx
        return idx

    def state_id(self, state: str) -> int:
        return self._add(state)

    @property
    def air(self) -> int:
        return 0

    # ------------------------------------------------------------------ access
    def in_bounds(self, x, y, z) -> bool:
        return 0 <= x < self.X and 0 <= y < self.Y and 0 <= z < self.Z

    def _tuple(self, state, allowed_range):
        if len(state) != len(allowed_range):
            raise TypeError(f"state must be {len(allowed_range)}-D")
        return tuple(int(v) for v in state)

    def put(self, x, y, z, state, *, skip_out_of_bounds: bool = False):
        x, y, z = int(x), int(y), int(z)
        if not (0 <= x < self.X and 0 <= y < self.Y and 0 <= z < self.Z):
            if skip_out_of_bounds:
                return self
            raise IndexError(f"put ({x},{y},{z}) is outside grid {self.X}x{self.Y}x{self.Z}")
        self.blocks[y, x, z] = self.state_id(state)
        return self

    def get(self, x, y, z) -> str:
        x, y, z = int(x), int(y), int(z)
        if not (0 <= x < self.X and 0 <= y < self.Y and 0 <= z < self.Z):
            raise IndexError(f"get ({x},{y},{z}) is outside grid")
        return self.palette[int(self.blocks[y, x, z])]

    def _bounds(self, x0, x1, y0, y1, z0, z1, clip):
        lo_x, hi_x = sorted((int(x0), int(x1)))
        lo_y, hi_y = sorted((int(y0), int(y1)))
        lo_z, hi_z = sorted((int(z0), int(z1)))
        if clip:
            lo_x, hi_x = max(lo_x, 0), min(hi_x, self.X - 1)
            lo_y, hi_y = max(lo_y, 0), min(hi_y, self.Y - 1)
            lo_z, hi_z = max(lo_z, 0), min(hi_z, self.Z - 1)
        else:
            if lo_x < 0 or hi_x >= self.X or lo_y < 0 or hi_y >= self.Y or lo_z < 0 or hi_z >= self.Z:
                raise ValueError(
                    f"fill box x[{lo_x},{hi_x}] y[{lo_y},{hi_y}] z[{lo_z},{hi_z}] "
                    f"is outside grid {self.X}x{self.Y}x{self.Z}"
                )
        if lo_x > hi_x or lo_y > hi_y or lo_z > hi_z:
            return None
        return lo_x, hi_x, lo_y, hi_y, lo_z, hi_z

    def fill(self, x0, x1, y0, y1, z0, z1, state, *, clip: bool = False):
        """Fill an inclusive box; coordinates may be given in any order."""
        bounds = self._bounds(x0, x1, y0, y1, z0, z1, clip)
        if bounds is None:
            return self
        lo_x, hi_x, lo_y, hi_y, lo_z, hi_z = bounds
        self.blocks[lo_y:hi_y + 1, lo_x:hi_x + 1, lo_z:hi_z + 1] = self.state_id(state)
        return self

    box = fill

    def clear(self, x0, x1, y0, y1, z0, z1, *, clip: bool = False):
        return self.fill(x0, x1, y0, y1, z0, z1, AIR, clip=clip)

    # ------------------------------------------------------------------ queries
    def count(self, state: str) -> int:
        cs = canonical_state(state)
        idx = self._index.get(cs)
        if idx is None:
            return 0
        return int(np.count_nonzero(self.blocks == idx))

    def bbox(self):
        occ = self.blocks != 0
        if not occ.any():
            return None
        ys = np.flatnonzero(occ.any(axis=(1, 2)))
        xs = np.flatnonzero(occ.any(axis=(0, 2)))
        zs = np.flatnonzero(occ.any(axis=(0, 1)))
        return {
            "min": (int(xs[0]), int(ys[0]), int(zs[0])),
            "max": (int(xs[-1]), int(ys[-1]), int(zs[-1])),
        }

    def stats(self) -> dict:
        counts = np.bincount(self.blocks.ravel(), minlength=len(self.palette))
        return {
            "size": (self.X, self.Y, self.Z),
            "volume": self.X * self.Y * self.Z,
            "palette_states": len(self.palette),
            "air": int(counts[0]),
            "non_air": int(counts[1:].sum()),
            "bbox": self.bbox(),
            "counts_by_state": {
                self.palette[i]: int(c) for i, c in enumerate(counts) if i > 0 and c
            },
        }

    # ------------------------------------------------------------------ IO
    def save(self, path, *, name: str = "Untitled", author: str = "", description: str = "",
             data_version: int = 5023, **kwargs) -> dict:
        from .litematic import write_litematic
        return write_litematic(
            path, self.blocks, self.palette, name=name, author=author,
            description=description, data_version=data_version, **kwargs,
        )

    @classmethod
    def from_litematic(cls, path, region: str | None = None) -> "Grid":
        from .litematic import read_litematic
        parsed = read_litematic(path, decode=True)
        regions = parsed["regions"]
        if region is None:
            region = next(iter(regions))
        info = regions[region]
        sx, sy, sz = info["size"]
        grid = cls(sx, sy, sz, palette=info["palette"])
        grid.blocks = np.ascontiguousarray(info["blocks"]).astype(np.uint16, copy=True)
        return grid
