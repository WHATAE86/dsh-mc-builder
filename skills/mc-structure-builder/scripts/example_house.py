#!/usr/bin/env python3
"""可运行示例：生成两层示例小屋 → 独立格式校验 → 严格结构审计 → 离线预览 → 交付审查闸门。

示例重点演示「合理性」：
  * 真楼梯（shapes.staircase）：3 格宽、6 级、梯梁支承、上方 2 格净空、顶层平台；
  * 比例协调的入口（shapes.archway + shapes.double_door）：2 格宽 3 格高拱门洞 + 2 格宽双开门；
  * 玩家尺度可达性（C6）、楼梯真实性（C7）、入口合理性（C8）、成品复算。
应打印 DEMO OK 且审查闸门 PASS。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcgen import Grid, shapes, curves  # noqa: E402
import deliver

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

DATA_VERSION = 5023  # Minecraft 26.3
SIZE = (33, 24, 33)  # X, Y, Z
FILE_STEM = "示例小屋_33x24x33"


def build() -> Grid:
    g = Grid(*SIZE)
    # terrain: y=3 is the ground surface (top y=4); house floor y=4 (top y=5)
    g.fill(0, 32, 0, 1, 0, 32, "stone")
    g.fill(0, 32, 2, 2, 0, 32, "dirt")
    g.fill(0, 32, 3, 3, 0, 32, "grass_block")
    # house footprint x 7..25, z 9..23
    g.fill(7, 25, 3, 3, 9, 23, "stone_bricks")      # foundation
    g.fill(7, 25, 4, 4, 9, 23, "oak_planks")        # ground floor (top y=5)
    for y in range(5, 15):                          # walls y=5..14 (two storeys)
        g.fill(7, 25, y, y, 9, 9, "oak_planks")
        g.fill(7, 25, y, y, 23, 23, "oak_planks")
        g.fill(7, 7, y, y, 9, 23, "oak_planks")
        g.fill(25, 25, y, y, 9, 23, "oak_planks")
    for x, z in ((7, 9), (25, 9), (7, 23), (25, 23)):
        g.fill(x, x, 5, 14, z, z, "oak_log")        # corner posts
    # upper floor platform at y=10 (top y=11) with a stairwell opening
    g.fill(8, 24, 10, 10, 10, 22, "oak_planks")
    g.clear(11, 16, 10, 10, 13, 15)                 # stairwell void above the flight
    # ceiling y=15
    g.fill(7, 25, 15, 15, 9, 23, "oak_planks")
    # gable roof y=16..22, ridge along x at z=16
    for k in range(7):
        half = 7 - k
        y = 16 + k
        mat = "dark_oak_planks" if k in (0, 6) else "oak_planks"
        g.fill(7, 25, y, y, 16 - half, 16 + half, mat)
    # chimney (2x2) through roof/upper floor
    g.fill(21, 22, 11, 23, 12, 13, "stone_bricks")
    # windows: lower row y=7, upper row y=12
    for x in (10, 12, 20, 22):
        g.put(x, 7, 9, "glass"); g.put(x, 12, 9, "glass")
        g.put(x, 7, 23, "glass"); g.put(x, 12, 23, "glass")
    for z in (12, 16, 20):
        g.put(7, 7, z, "glass"); g.put(7, 12, z, "glass")
        g.put(25, 7, z, "glass"); g.put(25, 12, z, "glass")
    # front entrance: proportional 2-wide 3-high arched opening with 2-wide double doors
    shapes.archway(g, 15, 5, 9, width=2, height=3, axis="x", depth=1, style="round", fill=None)
    shapes.double_door(g, 15, 5, 9, "spruce", facing="south", axis="x", count=2)
    # lanterns flanking the entrance on the grass (discoverable entrance)
    for x in (14,17):
        g.fill(x,x,4,5,7,7,'stone_bricks')
        g.put(x,6,7,'lantern[hanging=false,waterlogged=false]')
    # east semicircular apse (rounded projection attaches outside the east wall): makes the CORE
    # footprint genuinely non-boxy and the east facade curved (no long flat wall plane).
    apse = [(dx, dz) for dx, dz in curves.disc_offsets(6.8, center=(0.0, 0.0)) if dx >= 1]
    apse_set = set(apse)
    acx, acz = 25, 16
    for dx, dz in apse:
        ax, az = acx + dx, acz + dz
        g.put(ax, 4, az, "oak_planks")       # apse floor (same level), supported by grass at y=3
        g.put(ax, 9, az, "oak_planks")       # apse ceiling
        boundary = any((dx + ex, dz + ez) not in apse_set for ex, ez in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if dx == 1 and abs(dz) < 7:
            continue
        if boundary:
            for yy in range(5, 10):
                if 6 <= yy <= 8 and (dx + dz) % 3 != 0:
                    g.put(ax, yy, az, "glass")    # alternating piers and glazing around the curve
                else:
                    g.put(ax, yy, az, "oak_planks")
    g.clear(25, 25, 5, 7, 14, 18)            # wide opening from main room into the apse
    for k, rad in enumerate((6.8, 5.4, 3.9, 2.4)):
        for dx, dz in curves.disc_offsets(rad, center=(0.0, 0.0)):
            if dx >= 1:
                g.put(acx + dx, 10 + k, acz + dz, "stone_bricks" if k == 0 else "dark_oak_planks")
    # interior of apse: a small reading table + lantern (kept clear of the opening)
    g.fill(28, 30, 5, 5, 15, 16, "oak_planks")
    g.put(29, 8, 18, "lantern[hanging=true,waterlogged=false]")
    # 1-block protruding pilasters/buttresses on the main walls break the long flat wall planes
    for x in (9, 13, 19, 23):
        g.fill(x, x, 4, 13, 8, 8, "stone_bricks")     # front (z=8)
        g.fill(x, x, 4, 13, 24, 24, "stone_bricks")   # back (z=24)
    for z in (11, 14, 17, 20):
        g.fill(6, 6, 4, 13, z, z, "stone_bricks")     # west (x=6)
    # real interior staircase: 6 steps east, 3 wide, open stringer, landing at upper floor
    shapes.staircase(g, 11, 5, 13, "east", steps=6, width=3, base="spruce", support="stone_bricks",
                     landing_depth=1, landing_base="oak_planks", railings=False, clear_headroom=True)
    # garden path (3 wide) from the door to the front edge
    g.fill(15, 16, 4, 4, 1, 8, "gravel")
    # pond: stone rim + 3x3 water at y=4
    g.fill(4, 8, 4, 4, 4, 8, "stone_bricks")
    g.fill(5, 7, 4, 4, 5, 7, "water[level=0]")
    # small tree
    g.fill(28, 28, 4, 7, 6, 6, "oak_log")
    g.fill(27, 29, 8, 8, 5, 7, "oak_leaves")
    g.fill(26, 30, 9, 9, 4, 8, "oak_leaves")
    g.fill(27, 29, 10, 10, 5, 7, "oak_leaves")
    # interior ground floor: table, bookshelf, hanging lantern
    g.fill(19, 21, 5, 5, 18, 19, "oak_planks")
    g.put(23, 5, 21, "bookshelf"); g.put(23, 6, 21, "bookshelf")
    g.put(20, 9, 16, "lantern[hanging=true,waterlogged=false]")
    # upper room: bed, bookshelf, hanging lantern
    shapes.bed(g, 19, 11, 20, "red", "east")
    g.put(23, 11, 21, "bookshelf"); g.put(23, 12, 21, "bookshelf")
    g.put(20, 14, 16, "lantern[hanging=true,waterlogged=false]")
    return g


def scene():
    return build(), dict(
        brief='两层木屋，半圆阅览室，通透直梯，双开门。',
        origin='原创两层书屋；未联网', revision='东侧接半圆阅览室，三格宽通透梯梁，入口灯移出步道。',
        buildings=[dict(name='示例小屋', box=[6,32,4,23,8,24], footprint_y=[5,9])],
        ground_y=3, roofs=['dark_oak_planks'], seeds=[[16,5,3]],
        targets=[[16,5,10],[27,5,16],[17,11,14],[18,11,14],[22,11,18],[23,11,12],[18,11,21]],
        portals=[[15,16,5,6,8,10]], section_z=14,
        views=[[[16,6.62,1.5],[16,7,11]],[[10,6.62,20],[14,7.4,14]],[[42,27,-15],[16,9,16]]])


def main(argv=None):
    result = deliver.main(scene,'示例小屋',DATA_VERSION,'示例输出',argv=argv)
    if not result and '--draft' not in (sys.argv if argv is None else argv):
        print('DEMO OK')
    return result


if __name__ == '__main__':
    sys.exit(main())
