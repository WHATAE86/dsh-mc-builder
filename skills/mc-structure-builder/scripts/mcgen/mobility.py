"""Opt-in B5 and C10 geometry checks, independent of SciPy and of interior mode."""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from typing import NamedTuple

import numpy as np

from . import audit
from .grid import parse_state


def _components(g, occupied, anchors):
    """Flood maximal Z runs, not individual voxels. Intervals are inclusive.

    Neighbouring rows overlap iff the runs have face contact. Remove each run
    from its sorted row as soon as it's queued. No full 3D label array or
    Python tuple per solid block, even for a filled 420 x 240 x 420 island.
    """
    rows = defaultdict(list)
    for y, layer in enumerate(g.blocks):
        plane = np.pad(occupied[layer], ((0, 0), (1, 1)))
        xs, edges = np.nonzero(plane[:, 1:] != plane[:, :-1])
        for x, lo, hi in zip(xs[::2].tolist(), edges[::2].tolist(), edges[1::2].tolist()):
            rows[y, x].append((lo, hi - 1))

    for (sy, sx), spans in rows.items():
        while spans:
            lo, hi = spans.pop()
            stack = [(sy, sx, lo, hi)]
            sample = [sx, sy, lo]
            x0 = x1 = sx
            y0 = y1 = sy
            z0, z1 = lo, hi
            size = hits = 0
            while stack:
                y, x, lo, hi = stack.pop()
                size += hi - lo + 1
                hits += sum(lo <= z <= hi for z in anchors.get((y, x), ()))
                x0, x1 = min(x0, x), max(x1, x)
                y0, y1 = min(y0, y), max(y1, y)
                z0, z1 = min(z0, lo), max(z1, hi)
                for ny, nx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
                    near = rows.get((ny, nx))
                    if not near:
                        continue
                    i = bisect_left(near, (lo,))
                    if i and near[i-1][1] >= lo:
                        i -= 1
                    while i < len(near) and near[i][0] <= hi:
                        stack.append((ny, nx, *near.pop(i)))
            yield size, [x0, x1, y0, y1, z0, z1], sample, hits


def anchored_attachment(g, boxes, anchors):
    """A floating box authorizes the extent, never all the pieces inside it.

    As in B5, y=0 is ground. Count every non-air, non-fluid cell, including
    decorative blocks. This tests voxel adjacency, not mechanical stability.
    """
    if not all(isinstance(items, (list, tuple)) and items for items in (boxes, anchors)):
        raise ValueError('floating_anchors 需要许可范围 floating 和非空实体锚点列表')
    for box in boxes:
        if not isinstance(box, (list, tuple)) or len(box) != 6 or any(type(n) is not int for n in box) or not all(
                0 <= a <= b < limit for a, b, limit in zip(box[::2], box[1::2], (g.X, g.Y, g.Z))):
            raise ValueError('floating 范围须按 x0,x1,y0,y1,z0,z1 登记且不得越界')
    excluded = audit.NON_SUPPORT_BASES | {'minecraft:cave_air', 'minecraft:void_air'}
    occupied = np.array([parse_state(s)[0] not in excluded for s in g.palette])
    by_row = defaultdict(set)
    issues = []
    problems = 0
    for point in anchors:
        if (not isinstance(point, (list, tuple)) or len(point) != 3
                or any(type(v) is not int for v in point) or not audit._in_boxes(*point, boxes)):
            raise ValueError('floating_anchors 须为 floating 范围内的整数实体坐标 [x,y,z]')
        x, y, z = point
        if z in by_row[y, x]:
            raise ValueError('floating_anchors 锚点坐标重复')
        by_row[y, x].add(z)
        if not occupied[g.blocks[y, x, z]]:
            problems += 1
            if len(issues) < 40:
                issues.append(dict(kind='missing_anchor', pos=list(point), block=g.get(x, y, z)))

    total = grounded = allowed = large = detached = 0
    for size, box, sample, hits in _components(g, occupied, by_row):
        total += 1
        if box[2] == 0:
            grounded += 1
            continue
        inside = audit._bbox_in_boxes(*box, boxes)
        if inside and hits:
            allowed += 1
            continue
        problems += 1
        detached += size
        large += size >= 32
        if len(issues) < 40:
            issues.append(dict(kind='unanchored_component' if inside else 'outside_floating_box',
                               pos=sample, size=size, bbox=box, anchors=hits))
    return dict(components=total, grounded=grounded, ungrounded_large=large,
                allowed_floating=allowed, anchors=len(anchors), detached_blocks=detached,
                problems=problems, samples=issues, ok=not problems)


_FACING = {'east': (1, 0), 'west': (-1, 0), 'south': (0, 1), 'north': (0, -1)}


class _Surface(NamedTuple):
    feet: float
    ceiling: float
    uphill: tuple | None

    def edge(self, side):
        # A bottom stair's low half is opposite its facing. At the centre
        # (and when crossing sideways), the player's footprint meets the high half.
        dx, dz = side
        return self.feet - .5 if self.uphill == (-dx, -dz) else self.feet


def _profile(state):
    """Top, uphill direction, underside. None underside means clear body space."""
    base, props = parse_state(state)
    clear, height, full, _, stair = audit._classify_state(state)
    if base in audit.FLUIDS:
        return 0, None, 0
    if clear:
        return 0, None, None
    if base.endswith('_slab'):
        return height, None, .5 if props.get('type') == 'top' else 0
    if stair and props.get('half', 'bottom') == 'bottom' and props.get('shape', 'straight') == 'straight':
        facing = _FACING.get(props.get('facing'))
        if facing:
            return 1, facing, 0
    # No assumed walkable tread for corner/inverted stairs, fences or furniture.
    return int(full), None, 0


def _surface(g, profiles, x, y, z):
    if not g.in_bounds(x, y, z):
        return None
    top, uphill, _ = profiles[g.blocks[y, x, z]]
    if not top:
        return None
    ceiling = g.Y  # require the model to contain the clearance being claimed
    for cy in range(y+1, min(y+4, g.Y)):
        underside = profiles[g.blocks[cy, x, z]][2]
        if underside is not None:
            ceiling = cy + underside
            break
    return _Surface(y + top, ceiling, uphill)


def _validate_route(g, points):
    if not isinstance(points, (list, tuple)) or len(points) < 2:
        raise ValueError('主路至少需要起止两个脚点')
    previous = None
    for point in points:
        if not isinstance(point, (list, tuple)) or len(point) != 3:
            raise ValueError('主路脚点应为 [x,feet_y,z]')
        x, y, z = point
        if (type(x) is not int or type(z) is not int or type(y) not in (int, float)
                or not (0 <= x < g.X and 0 <= z < g.Z and 0 < y <= g.Y) or y % .5):
            raise ValueError('主路脚点越界或不在整格 X/Z、半格 Y 上')
        if previous is not None and (x == previous[0]) == (z == previous[2]):
            raise ValueError('相邻脚点应沿 X 或 Z 延伸，拐弯处请加脚点')
        previous = point


def _trace(g, profiles, points):
    """Trace each registered centreline, never route around an obstacle via C6."""
    x, feet, z = points[0]
    here = _surface(g, profiles, x, int(feet - .5), z)
    if not here or here.feet != feet:
        return dict(kind='wrong_feet', at=list(points[0]))
    if here.ceiling - feet < 1.8:
        return dict(kind='headroom', at=list(points[0]), ceiling=here.ceiling)
    for tx, target_y, tz in points[1:]:
        length = abs(tx - x) + abs(tz - z)
        dx, dz = (tx - x) // length, (tz - z) // length
        for _ in range(length):
            x, z = x + dx, z + dz
            edge = here.edge((dx, dz))
            # An upper tread precludes standing on the block directly under it.
            for sy in (int(edge), int(edge)-1):
                there = _surface(g, profiles, x, sy, z)
                if there:
                    break
            if not there or abs(there.edge((-dx, -dz)) - edge) > .5:
                return dict(kind='step_or_gap', at=[x, edge, z], previous=[x-dx, here.feet, z-dz])
            # A 0.6-wide body can already touch the high half of a stair
            # (0.5 from the edge) while still under the previous lintel.
            high = max(here.feet, there.feet)
            clearance = min(here.ceiling, there.ceiling) - high
            if clearance < 1.8:
                return dict(kind='headroom', at=[x, there.feet, z], clearance=clearance)
            here = there
        if here.feet != target_y:
            return dict(kind='wrong_feet', at=[tx, target_y, tz], actual=here.feet)
    return None


def no_jump_routes(g, routes):
    """Ordered cardinal segments; actual feet Y (bottom slab +0.5, stair centre +1).

    Dry, one-column walking route with 1.8 headroom, ±0.5 at each tread.
    Uses C6 door/body conventions, not a full game collision or physics engine.
    """
    if not isinstance(routes, (list, tuple)) or not routes:
        raise ValueError('no_jump_routes 需要非空主路列表')
    profiles = [_profile(s) for s in g.palette]
    issues, names = [], set()
    for route in routes:
        if not isinstance(route, dict) or not isinstance(route.get('name'), str):
            raise ValueError('主路需登记 name 和 points')
        name = route['name'].strip()
        if not name or name in names:
            raise ValueError('主路名称为空或重复')
        names.add(name)
        points = route.get('points')
        _validate_route(g, points)
        issue = _trace(g, profiles, points)
        if issue:
            issues.append(dict(name=name, **issue))
    return dict(checked=len(routes), problems=len(issues), samples=issues[:12])
