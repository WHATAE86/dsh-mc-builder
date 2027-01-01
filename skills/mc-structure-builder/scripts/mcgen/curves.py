"""Curved / non-box geometry helpers (round towers, cones, domes, arches).

All helpers are voxel approximations and write plain block states through `Grid.put/fill`,
so they work with any target-version material. Coordinates:
  * (cx, cz) is the anchor block column; `center=(dx, dz)` shifts the geometric centre
    relative to that anchor in block units (e.g. center=(0.5, 0.5) for an even diameter).
  * radius is measured in blocks; a cell is inside when its centre is within radius + 0.5.
  * y grows upward, y_base is the lowest layer.

Use these to break up "box + pyramid roof" buildings: round corner towers, apse, domed
pavilions, conical turrets, curved roofs, arched windows/doors.  Always keep structural
logic (B1/B3) in mind: layered_dome/cone_roof shrink upward so every layer rests on the
one below; overhanging eaves or bulging onion domes need corbels/support and explicit
audit (pass check_monotonic=False for custom profiles).
"""
from __future__ import annotations

import math


def disc_offsets(radius: float, center: tuple[float, float] = (0.0, 0.0)) -> list[tuple[int, int]]:
    """Integer (dx, dz) offsets inside a circle of `radius` around `center`."""
    if radius <= 0:
        raise ValueError("radius must be positive")
    cx, cz = float(center[0]), float(center[1])
    lim = float(radius) + 0.5
    lim2 = lim * lim
    x0, x1 = math.ceil(cx - lim), math.floor(cx + lim)
    z0, z1 = math.ceil(cz - lim), math.floor(cz + lim)
    out = []
    for dz in range(z0, z1 + 1):
        for dx in range(x0, x1 + 1):
            ex, ez = dx - cx, dz - cz
            if ex * ex + ez * ez <= lim2:
                out.append((dx, dz))
    return out


def cylinder(g, cx: int, cz: int, radius: float, y0: int, y1: int, material: str, *,
             hollow: bool = False, wall: int = 1, center: tuple[float, float] = (0.0, 0.0)) -> int:
    """Fill a vertical cylinder (round tower body) from y0..y1 inclusive.

    hollow=True leaves an interior cavity (wall thickness `wall`, at least 1) so the
    tower can hold floors/stairs. Returns the number of cells written.
    """
    y0, y1 = sorted((int(y0), int(y1)))
    offs = disc_offsets(radius, center)
    if hollow:
        inner = disc_offsets(radius - max(1, int(wall)), center) if radius - max(1, int(wall)) > 0 else []
        inner_set = set(inner)
        offs = [o for o in offs if o not in inner_set]
    n = 0
    for y in range(y0, y1 + 1):
        for dx, dz in offs:
            g.put(cx + dx, y, cz + dz, material)
            n += 1
    return n


def layered_dome(g, cx: int, cz: int, radii: list[float], y_base: int, material: str, *,
                 center: tuple[float, float] = (0.0, 0.0), check_monotonic: bool = True) -> int:
    """Fill successive horizontal discs with the given radii (one radius per y layer).

    Radii must be non-increasing from bottom to top for natural support; pass
    check_monotonic=False for deliberate onion-dome bulges/overhangs (then audit support).
    Returns number of layers written.
    """
    prev = None
    layers = 0
    for i, r in enumerate(radii):
        r = float(r)
        if r <= 0:
            continue
        if check_monotonic and prev is not None and r > prev + 1e-9:
            raise ValueError(f"radii must be non-increasing for a supported dome: layer {i} radius {r} > {prev}")
        prev = r
        for dx, dz in disc_offsets(r, center):
            g.put(cx + dx, int(y_base) + i, cz + dz, material)
        layers += 1
    if layers == 0:
        raise ValueError("radii must contain at least one positive value")
    return layers


def dome(g, cx: int, cz: int, radius: float, y_base: int, material: str, *,
         height: int | None = None, center: tuple[float, float] = (0.0, 0.0)) -> int:
    """Hemispherical/ellipsoidal dome: layer radius = radius * sqrt(1 - (i/height)^2)."""
    if radius <= 0:
        raise ValueError("radius must be positive")
    h = int(height) if height else max(1, int(round(radius)))
    radii = []
    for i in range(h + 1):
        r = radius * math.sqrt(max(0.0, 1.0 - (i / h) ** 2))
        rr = int(round(r))
        if rr >= 1:
            radii.append(rr)
        elif i == h:
            radii.append(1)  # finial cell at the very top
    # enforce non-increasing after integer rounding
    for i in range(1, len(radii)):
        radii[i] = min(radii[i], radii[i - 1])
    return layered_dome(g, cx, cz, radii, y_base, material, center=center)


def cone_roof(g, cx: int, cz: int, radius: float, y_base: int, material: str, height: int,
              *, top: int = 1, center: tuple[float, float] = (0.0, 0.0)) -> int:
    """Conical / pyramidal roof (round tower spire, turret) shrinking linearly from
    `radius` at y_base to `top` at the last layer (height layers)."""
    if radius <= 0 or height < 1:
        raise ValueError("radius must be positive and height >= 1")
    radii = []
    for i in range(int(height)):
        if height == 1:
            r = radius
        else:
            r = radius - (radius - top) * i / (height - 1)
        radii.append(max(float(top), round(float(r), 2)))
    return layered_dome(g, cx, cz, radii, y_base, material, center=center)


def arch_offsets(width: int, height: int, style: str = "round") -> list[tuple[int, int]]:
    """2-D offsets (dx, dy) of a window/door arch mask, dx in 0..width-1, dy in 0..height-1
    with dy=0 at the bottom. style: 'round' (semicircular top), 'pointed' (gothic-ish
    pointed top) or 'flat' (rectangle).

    Usage: carve with g.clear(x0+dx, y0+dy, z0) or fill with stained glass / door.
    """
    width, height = int(width), int(height)
    if width < 1 or height < 2:
        raise ValueError("width >= 1 and height >= 2 required")
    if style not in ("round", "pointed", "flat"):
        raise ValueError("style must be round/pointed/flat")
    r = width / 2.0
    cc = (width - 1) / 2.0
    top = max(1, int(math.ceil(r)))
    spring = height - top
    out = []
    for dy in range(height):
        for dx in range(width):
            u = abs(dx - cc)
            if style == "flat" or dy < spring:
                ok = True
            elif style == "round":
                v = (dy - spring + 1) * (r / top)
                ok = (u * u + v * v) <= (r * r + 0.5)
            else:  # pointed
                v = (dy - spring + 1) / max(1.0, float(top))
                halfw = r * (1.0 - (v ** 1.6))
                ok = u <= halfw + 0.5
            if ok:
                out.append((dx, dy))
    return out


def annulus_offsets(inner_radius: float, outer_radius: float,
                    center: tuple[float, float] = (0.0, 0.0)) -> list[tuple[int, int]]:
    """Ring / annulus offsets: cells inside outer radius but outside inner radius.

    Useful for circular/arc-shaped galleries, ring terraces, curved flower beds,
    colonnade footprints and concentric plazas.
    """
    if outer_radius <= 0:
        raise ValueError("outer_radius must be positive")
    outer = disc_offsets(outer_radius, center)
    if inner_radius <= 0:
        return outer
    inner = set(disc_offsets(inner_radius, center))
    return [o for o in outer if o not in inner]


def arc_offsets(inner_radius: float, outer_radius: float, start_deg: float, end_deg: float,
                center: tuple[float, float] = (0.0, 0.0)) -> list[tuple[int, int]]:
    """Annular sector offsets between `start_deg` and `end_deg` (inclusive).

    Angles are measured clockwise from east in plan view: 0=east(+X), 90=south(+Z),
    180=west(-X), 270=north(-Z). If end_deg <= start_deg the sector wraps through 360°.
    Use for arc-shaped wings / curved terraces that follow a ring's curvature.
    """
    ring = annulus_offsets(inner_radius, outer_radius, center)
    cx, cz = float(center[0]), float(center[1])
    if float(start_deg) == float(end_deg) or abs(end_deg - start_deg) >= 360.0:
        return ring
    span = (end_deg - start_deg) % 360.0
    out = []
    for dx, dz in ring:
        ang = math.degrees(math.atan2(dz - cz, dx - cx)) % 360.0
        delta = (ang - start_deg) % 360.0
        if delta <= span + 1e-9:
            out.append((dx, dz))
    return out


# --------------------------------------------------------------------------- non-rectangular footprints
def rect_offsets(width: int, depth: int) -> list[tuple[int, int]]:
    """Solid rectangular footprint offsets (dx, dz) for dx in 0..width-1, dz in 0..depth-1."""
    if width < 1 or depth < 1:
        raise ValueError("width and depth must be >= 1")
    return [(dx, dz) for dz in range(depth) for dx in range(width)]


def l_shape_offsets(width: int, depth: int, notch_w: int, notch_d: int,
                    corner: str = "ne") -> list[tuple[int, int]]:
    """L-shaped footprint: rectangle minus a corner notch.

    corner: 'ne' (dx>=width-notch_w, dz<notch_d), 'nw', 'se' or 'sw'.
    """
    if not (0 < notch_w < width and 0 < notch_d < depth):
        raise ValueError("notch_w/notch_d must be between 0 and width/depth")
    if corner not in ("ne", "nw", "se", "sw"):
        raise ValueError("corner must be ne/nw/se/sw")
    out = []
    for dz in range(depth):
        for dx in range(width):
            if corner == "ne":
                notch = dx >= width - notch_w and dz < notch_d
            elif corner == "nw":
                notch = dx < notch_w and dz < notch_d
            elif corner == "se":
                notch = dx >= width - notch_w and dz >= depth - notch_d
            else:
                notch = dx < notch_w and dz >= depth - notch_d
            if not notch:
                out.append((dx, dz))
    return out


def u_shape_offsets(width: int, depth: int, courtyard_w: int, courtyard_d: int,
                    opening: str = "north") -> list[tuple[int, int]]:
    """U-shaped footprint: rectangle minus a centered courtyard open to one side.

    opening: 'north' (courtyard at dz<depth), 'south', 'west' (at dx<depth) or 'east'.
    For west/east, courtyard_w is measured along z and courtyard_d along x.
    """
    if opening not in ("north", "south", "west", "east"):
        raise ValueError("opening must be north/south/west/east")
    out = []
    for dz in range(depth):
        for dx in range(width):
            if opening in ("north", "south"):
                u0 = (width - courtyard_w) // 2
                in_u = u0 <= dx < u0 + courtyard_w
                in_d = dz < courtyard_d if opening == "north" else dz >= depth - courtyard_d
            else:
                v0 = (depth - courtyard_w) // 2
                in_u = v0 <= dz < v0 + courtyard_w
                in_d = dx < courtyard_d if opening == "west" else dx >= width - courtyard_d
            if not (in_u and in_d):
                out.append((dx, dz))
    return out


def t_shape_offsets(width: int, depth: int, stem_w: int, bar_d: int) -> list[tuple[int, int]]:
    """T-shaped footprint: top cross bar (width x bar_d) + centered stem down to depth."""
    if not (0 < stem_w < width and 0 < bar_d < depth):
        raise ValueError("stem_w and bar_d must be within the footprint")
    s0 = (width - stem_w) // 2
    return [(dx, dz) for dz in range(depth) for dx in range(width)
            if dz < bar_d or (s0 <= dx < s0 + stem_w)]


def cross_offsets(width: int, depth: int, arm_w: int, arm_d: int) -> list[tuple[int, int]]:
    """Cross / plus footprint: vertical bar (arm_w x depth) union horizontal bar (width x arm_d)."""
    if not (0 < arm_w < width and 0 < arm_d < depth):
        raise ValueError("arm_w and arm_d must be within the footprint")
    a0 = (width - arm_w) // 2
    b0 = (depth - arm_d) // 2
    return [(dx, dz) for dz in range(depth) for dx in range(width)
            if (a0 <= dx < a0 + arm_w) or (b0 <= dz < b0 + arm_d)]


def octagon_offsets(width: int, depth: int, cut: int) -> list[tuple[int, int]]:
    """Octagonal / chamfered-corner footprint: rectangle with all four corners cut by `cut`."""
    if not (0 <= cut < min(width, depth) // 2):
        raise ValueError("cut must be >=0 and smaller than half the shorter side")
    out = []
    for dz in range(depth):
        for dx in range(width):
            if (dx < cut and dz < cut) or (dx >= width - cut and dz < cut) or \
                    (dx < cut and dz >= depth - cut) or (dx >= width - cut and dz >= depth - cut):
                continue
            out.append((dx, dz))
    return out
