"""The Meridian Court: a small original academy and a reusable vaulted hall kit.

Bays are intersecting circular rooms, not separate buildings. Their union gives
one continuous floor, a clerestory where the ceiling steps, and no internal
partition to punch through. Coordinates, boxes and height bands are inclusive.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import hypot, sqrt

from .curves import arch_offsets, disc_offsets
from .grid import Grid
from .shapes import slab


@dataclass(frozen=True)
class Bay:
    x: int
    z: int
    radius: int
    height: int  # floor to ceiling beam
    rise: int    # roof above beam, excluding finial
    dome: bool = False


_DIR = {'north': (0, -1), 'east': (1, 0), 'south': (0, 1), 'west': (-1, 0)}
ROOFS = ('dark_prismarine', 'prismarine_bricks', 'oxidized_copper', 'gold_block')
_LAMP = 'lantern[hanging=false,waterlogged=false]'
_HANG = 'lantern[hanging=true,waterlogged=false]'
_PILLAR = 'quartz_pillar[axis=y]'


def _roof(g, b, x, z, beam):
    """Contiguous columns over a timber deck; round caps or swept spires."""
    u, v = abs(x - b.x), abs(z - b.z)
    t = min(1.0, hypot(u, v) / (b.radius + .5))
    profile = sqrt(1 - t*t) if b.dome else (1 - t)**1.5
    top = beam + 1 + round((b.rise - 1) * profile)
    g.put(x, beam, z, 'spruce_planks' if t < .9 else 'chiseled_quartz_block')
    g.fill(x, x, beam + 1, top, z, z, 'dark_prismarine')
    # Eight ribs tie the eaves to the finial. Only the roof uses these states.
    if not u or not v:
        material = 'gold_block' if t < .9 else 'dark_prismarine'
    elif u == v or t > .91:
        material = 'dark_prismarine'
    else:
        material = 'oxidized_copper' if b.dome else 'prismarine_bricks'
    g.put(x, top, z, material)
    if not (u or v):
        for i, state in enumerate(('gold_block', 'sea_lantern', 'gold_block', 'end_rod[facing=up]'), 1):
            g.put(x, top + i, z, state)


def _wall(g, b, x, z, base, beam):
    """Recessed blue lancets between white piers, repeated up tall drums."""
    u, v = sorted((abs(x - b.x), abs(z - b.z)))
    pier = u in (2, 3) or v - u == 2
    g.fill(x, x, base, beam - 1, z, z, _PILLAR if pier else 'smooth_quartz')
    g.put(x, base, z, 'stone_bricks' if pier else 'polished_diorite')
    g.put(x, beam - 1, z, 'chiseled_quartz_block' if pier else 'quartz_bricks')
    if pier:
        g.put(x, beam - 2, z, 'honeycomb_block')
    elif u < 2 or v - u <= 1:
        for sill in range(base + 2, beam - 3, 8):
            tip = min(sill + 5, beam - 2) - (u == 1)
            g.fill(x, x, sill, tip - 1, z, z, 'light_blue_stained_glass')
            g.put(x, tip, z, 'cyan_stained_glass' if u else 'yellow_stained_glass')


def _portal(g, b, floor, direction):
    dx, dz = direction
    opening = set(arch_offsets(5, 7, 'pointed'))
    surround = set(arch_offsets(7, 8, 'pointed'))
    for side in range(-3, 4):
        x = b.x + dx*b.radius + dz*side
        z = b.z + dz*b.radius + dx*side
        for dy in range(8):
            if (side + 3, dy) not in surround:
                continue
            state = 'air' if (side + 2, dy) in opening else _PILLAR
            if dy == 7:
                state = 'sea_lantern'
            g.put(x, floor + 1 + dy, z, state)
            g.put(x + dx, floor + 1 + dy, z + dz, state)
        if abs(side) == 3:
            g.put(x + dx, floor + 4, z + dz, 'honeycomb_block')
            g.fill(x + 2*dx, x + 2*dx, floor + 1, floor + 2, z + 2*dz, z + 2*dz, 'chiseled_quartz_block')
            g.put(x + 2*dx, floor + 3, z + 2*dz, _LAMP)


def pavilion(g, name, bays, *, facing, ground_y=1):
    """Build on clear level terrain; return an E9/E10 registration dictionary.

    Supply overlapping Bay objects. The first bay gets the cardinal portal;
    leave its central seven facade columns and two blocks outside them clear.
    Example: pavilion(g, 'Study', [Bay(12, 12, 8, 12, 9)], facing='south').
    """
    if not bays or facing not in _DIR:
        raise ValueError('need at least one bay and a cardinal facing')
    cells = {}
    for b in bays:
        if b.radius < 6 or b.height < 9 or b.rise < 2:
            raise ValueError('minimum bay radius/height/rise: 6/9/2')
        for u, v in disc_offsets(b.radius):
            key = b.x + u, b.z + v
            if key not in cells or b.height > cells[key].height:
                cells[key] = b
    dx, dz = _DIR[facing]
    first = bays[0]
    px, pz = first.x + dx*(first.radius + 2), first.z + dz*(first.radius + 2)
    xs, zs = zip(*cells)
    x0, x1 = min(min(xs), px), max(max(xs), px)
    z0, z1 = min(min(zs), pz), max(max(zs), pz)
    top = ground_y + max(b.height + b.rise + 4 for b in bays)
    if not (g.in_bounds(x0, ground_y, z0) and g.in_bounds(x1, top, z1)):
        raise ValueError('pavilion including portal and finial exceeds grid')
    for (x, z), b in cells.items():
        beam = ground_y + b.height
        radius = round(hypot(x - b.x, z - b.z))
        floor = 'birch_planks' if radius <= b.radius - 3 else 'spruce_planks'
        if radius == b.radius - 3:
            floor = 'yellow_terracotta' if b.dome else 'cyan_terracotta'
        g.put(x, ground_y, z, floor)
        # Only wall off the exposed portion of each step in the ceiling.
        # Include diagonals: a curved one-cell skin must meet face-to-face at
        # each bend, not merely touch at a corner (also for E9's 4-connectivity).
        neighbours = [cells.get((x + u, z + v)) for u in (-1, 0, 1) for v in (-1, 0, 1)]
        low = min(n.height if n else 0 for n in neighbours)
        if low < b.height:
            _wall(g, b, x, z, ground_y + low + 1, beam)
        _roof(g, b, x, z, beam)
    _portal(g, first, ground_y, (dx, dz))
    for b in bays:
        # Keep the centre line free for viewing; hang a quartet from the deck.
        for u, v in ((-2, -2), (-2, 2), (2, -2), (2, 2)):
            x, z = b.x + u, b.z + v
            if cells[x, z] == b:
                g.fill(x, x, ground_y + 6, ground_y + b.height - 1, z, z,
                       'dark_oak_fence[east=false,north=false,south=false,waterlogged=false,west=false]')
                g.put(x, ground_y + 5, z, _HANG)
    return {'name': name, 'box': [x0, x1, ground_y, top, z0, z1],
            'footprint_y': [ground_y + 4, ground_y + 8]}


def _court(g):
    g.fill(0, 70, 0, 0, 0, 70, 'stone')
    g.fill(0, 70, 1, 1, 0, 70, 'grass_block[snowy=false]')
    # Four paved approaches meet at an eight-pointed solar mosaic.
    for x in range(17, 54):
        for z in range(25, 71):
            u, v = abs(x - 35), abs(z - 42)
            r = round(hypot(u, v))
            if r <= 11:
                a, b = sorted((u, v))
                star = 2*a + b <= 8 or 3*b - a <= 12
                tile = 'yellow_terracotta' if star else 'cyan_terracotta'
                if r in (9, 11):
                    tile = 'polished_diorite'
                if r == 10 or r <= 1:
                    tile = 'sea_lantern' if not a else 'smooth_quartz'
            elif min(u, v) <= 3:
                tile = 'stone_bricks' if min(u, v) == 3 else 'polished_diorite'
            else:
                continue
            g.put(x, 1, z, tile)
    for x in (29, 41):
        for z in (31, 53, 63):
            g.fill(x, x, 2, 3, z, z, _PILLAR)
            g.put(x, 4, z, _LAMP)
    for x, z, r in ((25, 32, 3), (45, 32, 3), (25, 65, 3), (46, 60, 4),
                    (6, 66, 3), (62, 67, 2), (4, 3, 2), (66, 3, 2)):
        for u, v in disc_offsets(r):
            if hypot(u, v) >= r - .5:
                slab(g, x + u, 2, z + v, 'smooth_quartz')
            elif (u + 2*v) % 3:
                g.put(x + u, 2, z + v, 'azure_bluet' if v % 2 else 'allium')
            else:
                g.put(x + u, 2, z + v, 'flowering_azalea_leaves[distance=7,persistent=true,waterlogged=false]')


def _furnish(g):
    # Meridian lectern, a gold-edged aisle and paired writing benches.
    g.fill(34, 36, 1, 1, 12, 26, 'blue_wool')
    for x in (33, 37):
        g.fill(x, x, 1, 1, 12, 26, 'yellow_terracotta')
    g.fill(32, 38, 2, 2, 10, 10, 'dark_oak_planks')
    g.put(35, 3, 10, 'lectern[facing=south,has_book=false,powered=false]')
    for x in (32, 38):
        g.put(x, 3, 10, _LAMP)
    for x in (29, 39):
        for z in (14, 17, 20):
            g.fill(x, x+2, 2, 2, z, z, 'dark_oak_planks')
            for k in range(3):
                slab(g, x+k, 2, z+1, 'spruce')
            g.put(x+1, 3, z, 'white_candle[candles=2,lit=true,waterlogged=false]')
    for x in (8, 19, 51, 62):
        g.fill(x-3, x+3, 2, 4, 11, 11, 'bookshelf')
        g.put(x, 2, 16, 'cartography_table' if x < 35 else 'crafting_table')
    # West: book stacks, lamp-lit reading desks and a three-sided enchanting nook.
    for z in (29, 42, 55):
        for x in (7, 14):
            if z != 42 or x == 7:
                g.fill(x, x, 2, 5, z-3, z+3, 'bookshelf')
        g.fill(9, 12, 2, 2, z-2, z-2, 'spruce_planks')
        g.put(10, 3, z-2, _LAMP)
        slab(g, 11, 2, z-1, 'dark_oak')
    g.put(23, 2, 56, 'enchanting_table')
    g.fill(25, 25, 2, 3, 54, 58, 'bookshelf')
    for z in (54, 58):
        g.fill(21, 24, 2, 3, z, z, 'bookshelf')
    # East: specimen benches, brewing stations, cauldrons and barrel stores.
    for x, z in ((55, 30), (59, 42), (59, 56)):
        for side in (-3, 3):
            g.fill(x-3, x+3, 2, 2, z+side, z+side, 'polished_andesite')
            for offset, state in ((-3, _LAMP), (-1, 'potted_fern'), (1, 'potted_crimson_fungus'),
                                  (3, 'brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]')):
                g.put(x + offset, 3, z+side, state)
        g.put(x+3, 2, z, 'cauldron')
        g.put(x+3, 2, z+1, 'barrel[facing=west,open=false]')


def academy():
    """Return a deterministic Grid and JSON-ready audit + camera plan."""
    g = Grid(71, 50, 71)
    _court(g)
    halls = [
        ('子午星讲堂', 'south', [Bay(35, 15, 11, 23, 20), Bay(19, 12, 8, 12, 7, True),
                           Bay(51, 12, 8, 13, 8, True), Bay(8, 13, 6, 17, 12), Bay(62, 13, 6, 19, 13)]),
        ('回廊藏书馆', 'east', [Bay(11, 42, 9, 12, 10), Bay(11, 29, 7, 18, 13),
                          Bay(12, 55, 8, 10, 6, True), Bay(23, 56, 6, 9, 8)]),
        ('月露炼金室', 'west', [Bay(59, 42, 9, 11, 7, True), Bay(55, 30, 7, 16, 11),
                          Bay(59, 56, 8, 10, 6, True)]),
    ]
    buildings = [pavilion(g, name, bays, facing=facing) for name, facing, bays in halls]
    _furnish(g)
    return g, {
        'brief': '白塔魔法学院，三栋环抱星纹庭院，讲堂、藏书馆、炼金室，五格敞开拱门。',
        'origin': '原创基准：子午星院，非游戏截图。',
        'revision': '分开三座主楼，弧厅共享连续内庭；五格开敞拱门与星纹步道衔接。',
        'buildings': buildings, 'ground_y': 1, 'seeds': [[35, 2, 69]],
        'candidates': [dict(id='academy.reading', name='星院灯下阅览席', category='furniture',
                            box=[9,12,2,3,27,28], tags=['藏书馆','云杉','灯具'])],
        'targets': [[b.x, 2, b.z] if b.x != 23 else [22, 2, 56]
                    for _, _, bays in halls for b in bays],
        'roofs': list(ROOFS),
        'portals': [[33,37,2,4,25,29], [19,23,2,4,40,44], [47,51,2,4,40,44]],
        'views': [[[35.5, 4, 47], [35.5, 11, 20]], [[35.5, 3.6, 24], [35.5, 4, 10]],
                  [[62, 50, 97], [35, 10, 34]]],
    }
