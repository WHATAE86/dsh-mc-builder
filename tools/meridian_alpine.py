"""Original alpine buildings for the meridian component library.

Two contrasting, walkable structures generated deterministically as voxel grids:
  - buildings.chalet: 雪松山居, crossing high/low gables, timber frames,
    flower boxes, warm orange windows and a furnished living hall.
  - buildings.forge: 锻造工坊, an asymmetric stone chimney, an independent
    extending pergola, workbench, anvil and a safe flameless furnace.

Only ``mcgen.Grid`` is imported; no external assets and no repository writes.
"""
from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
_SCRIPTS = _TOOLS.parent / 'skills' / 'mc-structure-builder' / 'scripts'
for _p in (str(_SCRIPTS), str(_TOOLS), str(_TOOLS.parent / 'tests')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from mcgen import Grid  # noqa: E402

AIR = 'minecraft:air'


def _s(name: str) -> str:
    return 'minecraft:' + name


def _in(g: Grid, x: int, y: int, z: int) -> bool:
    return 0 <= x < g.X and 0 <= y < g.Y and 0 <= z < g.Z


def _put(g: Grid, x: int, y: int, z: int, state: str) -> None:
    if _in(g, x, y, z):
        g.put(x, y, z, state)


def _fill(g: Grid, x0, x1, y0, y1, z0, z1, state: str) -> None:
    g.fill(x0, x1, y0, y1, z0, z1, state, clip=True)


def _frame_wall(g: Grid, x0: int, x1: int, z0: int, z1: int, y0: int, y1: int,
                base: str, upper: str, timber: str, plinth_h: int = 2,
                posts: tuple[int, ...] = (), beam_ys: tuple[int, ...] = ()) -> None:
    """Stone plinth + timber upper wall with exposed posts and horizontal beams."""
    _fill(g, x0, x1, y0, min(y1, y0 + plinth_h - 1), z0, z1, base)
    if y1 >= y0 + plinth_h:
        _fill(g, x0, x1, y0 + plinth_h, y1, z0, z1, upper)
    for by in beam_ys:
        if y0 <= by <= y1:
            _fill(g, x0, x1, by, by, z0, z1, timber)
    for p in posts:
        if x0 == x1:
            if z0 <= p <= z1:
                _fill(g, x0, x0, y0, y1, p, p, timber)
        elif z0 == z1:
            if x0 <= p <= x1:
                _fill(g, p, p, y0, y1, z0, z1, timber)


def _window(g: Grid, axis: str, fixed: int, a0: int, a1: int, y0: int, y1: int,
            pane: str, frame: str, glow_side: int = 0, glow: str | None = None) -> None:
    """Glazed window with a dark frame; optional interior lamp bonded to the pane."""
    for a in range(a0 - 1, a1 + 2):
        for y in range(y0 - 1, y1 + 2):
            if a in (a0 - 1, a1 + 1) or y in (y0 - 1, y1 + 1):
                if axis == 'z':
                    _put(g, a, y, fixed, frame)
                else:
                    _put(g, fixed, y, a, frame)
    for a in range(a0, a1 + 1):
        for y in range(y0, y1 + 1):
            if axis == 'z':
                _put(g, a, y, fixed, pane)
            else:
                _put(g, fixed, y, a, pane)
    if glow is not None:
        ga = (a0 + a1) // 2
        gy = y0
        if axis == 'z':
            _put(g, ga, gy, fixed + glow_side, glow)
        else:
            _put(g, fixed + glow_side, gy, ga, glow)


def _flower_box(g: Grid, axis: str, fixed: int, a0: int, a1: int, y: int,
                flowers: tuple[str, ...]) -> None:
    """Timber sill, soil bed and flowers attached to the exterior face of a wall."""
    for i, a in enumerate(range(a0, a1 + 1)):
        if axis == 'z':
            _put(g, a, y, fixed, _s('dark_oak_planks'))
            _put(g, a, y + 1, fixed, _s('dirt'))
            _put(g, a, y + 2, fixed, _s(flowers[i % len(flowers)]))
        else:
            _put(g, fixed, y, a, _s('dark_oak_planks'))
            _put(g, fixed, y + 1, a, _s('dirt'))
            _put(g, fixed, y + 2, a, _s(flowers[i % len(flowers)]))


def _clear_door(g: Grid, axis: str, fixed: int, a0: int, a1: int, y0: int, y1: int) -> None:
    """Wide, doorless opening with 2+ blocks of clear headroom."""
    for a in range(a0, a1 + 1):
        for y in range(y0, y1 + 1):
            if axis == 'z':
                _put(g, a, y, fixed, AIR)
            else:
                _put(g, fixed, y, a, AIR)


def build_chalet() -> Grid:
    """雪松山居: crossing steep gables, cedar timberwork, blossom sills, warm rooms."""
    X, Y, Z = 22, 13, 18
    g = Grid(X, Y, Z)
    stone, plinth = _s('stone_bricks'), _s('polished_andesite')
    spruce, dark = _s('spruce_planks'), _s('dark_oak_planks')
    log, slate = _s('dark_oak_log'), _s('deepslate_tiles')
    copper, snow = _s('oxidized_copper'), _s('snow_block')
    orange, glow = _s('orange_stained_glass'), _s('shroomlight')

    # --- y=0 plinth and full-width alpine stone terrace
    _fill(g, 0, X - 1, 0, 0, 0, Z - 1, stone)
    for x in range(X):
        _put(g, x, 0, 0, plinth)
        _put(g, x, 0, Z - 1, plinth)
    for z in range(Z):
        _put(g, 0, 0, z, plinth)
        _put(g, X - 1, 0, z, plinth)
    # warm timber floors inside both volumes
    _fill(g, 3, 13, 0, 0, 4, 15, spruce)
    _fill(g, 16, 19, 0, 0, 2, 8, _s('oak_planks'))
    _fill(g, 6, 10, 0, 0, 3, 3, plinth)     # threshold
    _fill(g, 17, 18, 0, 0, 1, 1, plinth)    # side-wing threshold
    # woven rug pattern in the living hall (flat, walkable)
    for x in range(7, 11):
        for z in range(11, 14):
            _put(g, x, 0, z, _s('red_concrete') if (x + z) % 2 == 0 else _s('orange_terracotta'))

    # --- tall main hall A: x=2..14, z=3..16, walls y=1..6
    _frame_wall(g, 2, 2, 3, 16, 1, 6, stone, spruce, log, posts=(3, 8, 15), beam_ys=(3, 6))
    _frame_wall(g, 14, 14, 10, 16, 1, 6, stone, spruce, log, posts=(10, 16), beam_ys=(3, 6))
    _frame_wall(g, 2, 15, 3, 3, 1, 6, stone, spruce, log, posts=(2, 6, 10, 15), beam_ys=(3, 6))
    _frame_wall(g, 2, 14, 16, 16, 1, 6, stone, spruce, log, posts=(2, 8, 14), beam_ys=(3, 6))
    # generous arched front entrance, 3 wide x 3 high, no door
    _clear_door(g, 'z', 3, 7, 9, 1, 3)
    for x in (6, 10):
        _fill(g, x, x, 1, 5, 2, 3, log)
    _fill(g, 6, 10, 4, 4, 2, 2, dark)
    _fill(g, 7, 9, 4, 4, 3, 3, dark)

    # --- lower cross wing B: x=15..20, z=1..9 (right gable faces +X)
    _frame_wall(g, 15, 20, 1, 1, 1, 4, stone, spruce, log, posts=(15, 20), beam_ys=(3,))
    _frame_wall(g, 15, 20, 9, 9, 1, 4, stone, spruce, log, posts=(15, 20), beam_ys=(3,))
    _frame_wall(g, 20, 20, 1, 9, 1, 4, stone, spruce, log, posts=(2, 5, 9), beam_ys=(3,))
    _frame_wall(g, 15, 15, 1, 9, 1, 4, stone, spruce, log, posts=(1, 4, 9), beam_ys=(3,))
    # B front door (2 wide x 3 high) and wide interior connection to A
    _clear_door(g, 'z', 1, 17, 18, 1, 3)
    for z in (5, 6):
        _clear_door(g, 'x', 15, z, z, 1, 3)
    _fill(g, 16, 16, 1, 3, 1, 1, log)
    _fill(g, 19, 19, 1, 3, 1, 1, log)
    _fill(g, 16, 19, 4, 4, 1, 1, dark)

    # --- tall A roof: ridge along Z at x=8, 45-degree alpine pitch, ridge y=12
    for x in range(1, 16):
        ry = 12 - abs(x - 8)
        mat = copper if x == 8 else slate
        for z in range(2, 18):
            _put(g, x, ry, z, mat)
            if x in (1, 15):
                _put(g, x, ry - 1, z, dark)
        # dark timber bargeboards along the gable slopes
        for z in (2, 17):
            _put(g, x, ry - 1, z, dark)
        # snow settles on the low eaves rather than forming stripes up the gable
        if ry <= 6:
            for z in (2, 17):
                _put(g, x, ry + 1, z, snow)
    # gable end triangles (front z=3, back z=16)
    for z in (3, 16):
        for x in range(3, 14):
            ry = 12 - abs(x - 8)
            for y in range(7, ry):
                _put(g, x, y, z, dark if x in (5, 8, 11) or y == 8 else spruce)
        # luminous attic gable window
        gz = z + (1 if z == 3 else -1)
        _window(g, 'z', z, 7, 9, 8, 9, orange, dark, glow_side=(1 if z == 3 else -1), glow=glow)
        _put(g, 8, 8, gz, glow)

    # --- lower B roof: ridge along X at z=5, emerging from A's right slope
    for z in range(0, 11):
        ry = 9 - abs(z - 5)
        mat = copper if z == 5 else slate
        for x in range(15, 22):
            _put(g, x, ry, z, mat)
            if z in (0, 10):
                _put(g, x, ry - 1, z, dark)
        if ry <= 5:
            _put(g, 21, ry + 1, z, snow)
        for x in (15, 21):
            _put(g, x, ry - 1, z, dark)
    # valley gable wall at x=15 and right exposed gable end at x=20
    for x in (15, 20):
        for z in range(2, 9):
            ry = 9 - abs(z - 5)
            for y in range(5, ry):
                if x == 15 and z in (5, 6) and y <= 3:
                    continue
                _put(g, x, y, z, dark if z in (4, 6) or y == 6 else spruce)
    # right gable attic window (faces +X, visible in the preview)
    _window(g, 'x', 20, 4, 6, 6, 7, orange, dark, glow_side=-1, glow=glow)

    # --- front-facing timber porch over the main entrance
    for x in (6, 10):
        _fill(g, x, x, 1, 4, 1, 1, log)
    _fill(g, 6, 10, 4, 4, 1, 1, dark)
    _fill(g, 5, 11, 5, 5, 0, 2, slate)
    _fill(g, 5, 11, 4, 4, 0, 0, dark)
    for x in range(5, 12):
        _put(g, x, 6, 0, snow)
    for x in (7, 9):
        _put(g, x, 3, 1, _s('lantern[hanging=true,waterlogged=false]'))

    # --- glowing orange windows + flower boxes
    _window(g, 'z', 3, 4, 5, 4, 5, orange, dark, glow_side=1, glow=glow)
    _window(g, 'z', 3, 11, 12, 4, 5, orange, dark, glow_side=1, glow=glow)
    _flower_box(g, 'z', 2, 4, 5, 2, ('poppy', 'cornflower'))
    _flower_box(g, 'z', 2, 11, 12, 2, ('pink_tulip', 'oxeye_daisy'))
    _window(g, 'z', 1, 16, 16, 3, 4, orange, dark, glow_side=1, glow=glow)
    _flower_box(g, 'z', 0, 16, 16, 2, ('poppy',))
    _window(g, 'x', 20, 3, 4, 3, 4, orange, dark, glow_side=-1, glow=glow)
    _flower_box(g, 'x', 21, 3, 4, 2, ('cornflower', 'poppy'))
    _window(g, 'x', 14, 12, 13, 4, 5, orange, dark, glow_side=-1, glow=glow)
    _window(g, 'x', 2, 5, 6, 3, 4, orange, dark, glow_side=1, glow=glow)
    _window(g, 'x', 2, 11, 12, 3, 4, orange, dark, glow_side=1, glow=glow)

    # --- living-room interior: fireplace, dining table, shelves, beams, lanterns
    _fill(g, 6, 8, 1, 6, 16, 16, stone)       # stone hearth breast on back wall
    _fill(g, 7, 7, 1, 2, 15, 15, _s('black_concrete'))
    _put(g, 7, 1, 15, glow)                    # warm, flameless hearth glow
    _put(g, 7, 2, 15, _s('iron_bars'))
    _fill(g, 8, 8, 1, 3, 15, 15, copper)      # copper stove flue
    # exposed ceiling beams
    for z in (6, 10, 14):
        _fill(g, 3, 13, 6, 6, z, z, log)
    for z, x in ((6, 8), (10, 8), (14, 6)):
        _put(g, x, 5, z, _s('dark_oak_fence'))
        _put(g, x, 4, z, _s('lantern[hanging=true,waterlogged=false]'))
    # dining table with legs, lamp and benches
    for x in (5, 7):
        for z in (8, 9):
            _put(g, x, 1, z, dark)
    _fill(g, 5, 7, 2, 2, 8, 9, _s('oak_planks'))
    _put(g, 6, 3, 8, _s('lantern'))
    _fill(g, 4, 4, 1, 1, 8, 9, spruce)
    _fill(g, 8, 8, 1, 1, 8, 9, spruce)
    # bookcase, sideboard and pantry
    _fill(g, 3, 3, 1, 3, 10, 13, _s('bookshelf'))
    _fill(g, 3, 5, 1, 1, 14, 14, dark)
    _put(g, 4, 2, 14, _s('chest'))
    _put(g, 5, 2, 14, _s('barrel'))
    # side-wing sitting nook
    _put(g, 16, 1, 2, _s('barrel'))
    _put(g, 19, 1, 8, _s('chest'))
    _fill(g, 17, 18, 2, 2, 7, 8, _s('oak_planks'))
    _put(g, 17, 1, 7, dark)
    _put(g, 18, 1, 7, dark)
    _put(g, 17, 1, 8, dark)
    _put(g, 18, 1, 8, dark)
    # White infill between dark timbers, staggered slates and a stone flue.
    for x in (3,4,5,11,12,13):
        for y in (2,4,5,6):
            if g.get(x,y,3)==spruce:g.put(x,y,3,'white_terracotta')
    for x in range(1,16):
        y=12-abs(8-x)
        for z in (2,7,12,17):
            if g.get(x,y,z)==slate:g.put(x,y,z,'cobbled_deepslate')
    for x in (6,10):
        g.put(x,1,1,'chiseled_stone_bricks');g.put(x,4,0,'stripped_spruce_log[axis=z]')
        g.put(x,3,0,'lantern[hanging=true,waterlogged=false]')
    for x in range(5,12):
        g.put(x,6,0,'snow[layers=3]')
    for x in (3,4,12,13):
        g.put(x,0,0,'grass_block');g.put(x,1,0,'spruce_leaves[distance=7,persistent=true,waterlogged=false]')
    for x in (2,14):
        g.put(x,1,0,'cobblestone');g.put(x,2,0,'lantern[hanging=false,waterlogged=false]')
    for x,z in ((12,12),(13,12)):
        g.fill(x,x,6,10,z,z,'bricks');g.put(x,11,z,'stone_bricks')
        g.put(x,12,z,'brick_slab[type=bottom,waterlogged=false]')
    g.fill(7,9,0,0,0,2,'spruce_planks')
    return g


def build_forge() -> Grid:
    """锻造工坊: asymmetric masonry chimney, open pergola, anvil and flameless forge."""
    X, Y, Z = 20, 14, 16
    g = Grid(X, Y, Z)
    stone, tuff = _s('stone_bricks'), _s('tuff_bricks')
    deep, black = _s('deepslate_bricks'), _s('polished_blackstone')
    copper, dark = _s('oxidized_copper'), _s('dark_oak_planks')
    log, amber = _s('dark_oak_log'), _s('orange_stained_glass')

    # --- y=0 stone yard and workshop floor
    _fill(g, 0, X - 1, 0, 0, 0, Z - 1, tuff)
    for x in range(X):
        _put(g, x, 0, 0, stone)
        _put(g, x, 0, Z - 1, stone)
    for z in range(Z):
        _put(g, 0, 0, z, stone)
        _put(g, X - 1, 0, z, stone)
    _fill(g, 3, 10, 0, 0, 4, 13, _s('polished_andesite'))
    _fill(g, 12, 19, 0, 0, 2, 11, _s('cobblestone'))
    _fill(g, 6, 8, 0, 0, 3, 3, stone)
    # iron-studded apron pattern under the pergola
    for x in range(14, 19, 2):
        for z in range(3, 11, 2):
            _put(g, x, 0, z, _s('polished_andesite'))

    # --- main hall: x=2..11, z=3..14; low left eave, raised right eave
    _frame_wall(g, 2, 2, 3, 14, 1, 4, stone, deep, black, plinth_h=2, posts=(3, 9, 14))
    _frame_wall(g, 11, 11, 3, 14, 1, 6, stone, deep, black, plinth_h=2,
                posts=(3, 6, 10, 14), beam_ys=(5,))
    _frame_wall(g, 2, 11, 3, 3, 1, 4, stone, deep, black, plinth_h=2, posts=(2, 5, 11))
    _frame_wall(g, 2, 11, 14, 14, 1, 6, stone, deep, black, plinth_h=2, posts=(2, 8, 11))
    _clear_door(g, 'z', 3, 6, 8, 1, 3)
    _clear_door(g, 'x', 11, 6, 9, 1, 3)         # wide pass-through to the pergola
    for x in (5, 9):
        _fill(g, x, x, 1, 4, 3, 3, black)
    _fill(g, 5, 9, 4, 4, 3, 3, dark)
    _fill(g, 6, 8, 4, 4, 2, 2, copper)          # copper canopy hood over the door

    # --- asymmetric low-pitch roof (ridge at x=8, y=10; right slope shorter)
    for x in range(1, 13):
        ry = 10 - abs(x - 8)
        mat = copper if x in (8, 12) else deep
        for z in range(2, 15):
            _put(g, x, ry, z, mat)
            if x in (1, 12):
                _put(g, x, ry - 1, z, dark)
    # exposed rafters and gable end fills
    for z in (3, 14):
        for x in range(3, 11):
            ry = 10 - abs(x - 8)
            for y in range(5, ry):
                if x == 8 and y in (7, 8) and z == 3:
                    continue
                _put(g, x, y, z, black if x in (5, 8, 10) else deep)
        _window(g, 'z', z, 7, 9, 7, 8, amber, black,
                glow_side=(1 if z == 3 else -1), glow=_s('glowstone'))
    for z in range(5, 13, 3):
        _fill(g, 3, 11, 6, 6, z, z, log)

    # --- monumental off-centre stone chimney, x=3..6 z=11..14, up to y=13
    _fill(g, 3, 6, 1, 7, 11, 14, stone)
    _fill(g, 4, 6, 8, 10, 12, 14, stone)
    _fill(g, 4, 6, 11, 12, 11, 14, stone)
    _fill(g, 4, 6, 13, 13, 11, 13, copper)
    for y in (4, 7, 10):
        _fill(g, 3, 6, y, y, 11, 11, black)
    _fill(g, 4, 6, 12, 12, 11, 11, _s('iron_bars'))
    # flameless forge hearth: lit=false furnace + shielded glowstone behind bars
    _put(g, 4, 1, 10, _s('furnace[facing=south,lit=false]'))
    _put(g, 5, 1, 10, _s('glowstone'))
    _put(g, 5, 2, 10, _s('iron_bars'))
    _fill(g, 3, 6, 1, 1, 10, 10, black)
    _put(g, 4, 1, 10, _s('furnace[facing=south,lit=false]'))
    _put(g, 5, 1, 10, _s('glowstone'))
    _put(g, 3, 2, 10, copper)
    _put(g, 6, 2, 10, copper)

    # --- independent extending pergola: x=13..19, z=2..10
    for x in (13, 19):
        for z in (2, 6, 10):
            _fill(g, x, x, 1, 6, z, z, log)
            _put(g, x, 1, z, black)            # iron shoe at the post foot
    _fill(g, 13, 13, 6, 6, 2, 10, dark)
    _fill(g, 19, 19, 6, 6, 2, 10, dark)
    _fill(g, 13, 19, 5, 5, 2, 2, dark)
    _fill(g, 13, 19, 5, 5, 10, 10, dark)
    for z in (2, 5, 8, 10):
        _fill(g, 12, 19, 7, 7, z, z, log)
    # copper drip edge and trellis screen
    for z in (2, 5, 8, 10):
        _put(g, 19, 8, z, copper)
    for z in (3, 4, 5):
        _fill(g, 19, 19, 2, 4, z, z, _s('iron_bars'))
    for x, z in ((16, 5), (16, 8)):
        _put(g, x, 6, z, _s('dark_oak_fence'))
        _put(g, x, 5, z, _s('lantern[hanging=true,waterlogged=false]'))

    # --- smithing equipment: anvil, quench tub, workbenches, stock
    _put(g, 15, 1, 7, _s('polished_andesite'))
    _put(g, 15, 2, 7, _s('anvil[facing=east]'))
    _put(g, 14, 1, 9, _s('cauldron'))
    _put(g, 17, 1, 4, _s('crafting_table'))
    _put(g, 17, 1, 5, _s('smithing_table'))
    _put(g, 18, 1, 3, _s('barrel'))
    _put(g, 18, 1, 9, _s('chest'))
    _put(g, 16, 1, 3, _s('light_gray_concrete'))
    _put(g, 16, 2, 3, _s('copper_block'))
    _put(g, 18, 1, 6, _s('grindstone'))
    # hall work area
    _put(g, 9, 1, 8, _s('crafting_table'))
    _put(g, 9, 1, 12, _s('barrel'))
    _put(g, 9, 1, 13, _s('chest'))
    _put(g, 8, 1, 11, _s('anvil[facing=south]'))
    _put(g, 3, 1, 5, _s('iron_bars'))
    _put(g, 3, 1, 6, _s('iron_bars'))
    # industrial amber windows with iron grilles
    _window(g, 'x', 2, 6, 8, 3, 4, amber, black,
            glow_side=1, glow=_s('glowstone'))
    _window(g, 'z', 3, 2, 3, 3, 4, amber, black,
            glow_side=1, glow=_s('shroomlight'))
    _put(g, 7, 5, 8, _s('dark_oak_fence'))
    _put(g, 7, 4, 8, _s('lantern[hanging=true,waterlogged=false]'))
    for x in (5,9):
        g.fill(x,x,1,3,2,2,'polished_basalt[axis=y]')
        g.put(x,4,2,'exposed_copper');g.put(x,4,1,'dark_oak_planks')
        g.put(x,3,1,'lantern[hanging=true,waterlogged=false]')
    for x in (13,19):
        g.put(x,2,2,'exposed_copper');g.put(x,6,2,'exposed_copper')
        g.put(x,1,1,'barrel[facing=up,open=false]')
    for x in (14,18):g.put(x,4,2,'lantern[hanging=true,waterlogged=false]')
    for x in (2,3,4):
        g.put(x,1,1,'barrel[facing=north,open=false]')
        g.put(x,2,1,'raw_iron_block' if x==3 else 'copper_block')
    for z in (3,8,13):
        for x in range(2,12):
            y=10-abs(x-8)
            if g.get(x,y,z)==deep:g.put(x,y,z,'polished_deepslate')
    return g


def _item(uid: str, name: str, description: str, tags: tuple[str, ...],
          grid: Grid, entry: tuple[int, int, int],
          target: tuple[int, int, int]) -> dict:
    return {
        'id': uid, 'name': name, 'description': description,
        'tags': list(tags), 'grid': grid, 'entry': entry, 'target': target,
    }


def buildings() -> list[dict]:
    """Return the two original alpine buildings with foot-level entry/target points."""
    chalet = build_chalet()
    forge = build_forge()
    return [
        _item(
            'buildings.chalet', '雪松山居',
            '高低交叉山墙的雪松木山居：陡坡板岩屋顶覆雪、外露深橡木梁架、花台窗箱与橙色亮窗，'
            '前廊吊灯通向带壁炉、餐桌与书柜的起居厅。',
            ('山居', '交叉山墙', '木构', '花台', '亮窗'),
            chalet, (8, 1, 2), (8, 1, 6),
        ),
        _item(
            'buildings.forge', '锻造工坊',
            '石砌不对称高烟囱与铁件格栅的锻造工坊，右侧独立伸展木棚架下设铁砧、淬火槽与工作台，'
            '炉膛以隔栅暖光表现热度而无明火。',
            ('工坊', '石烟囱', '棚架', '铁砧', '无明火'),
            forge, (7, 1, 2), (7, 1, 7),
        ),
    ]


if __name__ == '__main__':
    for b in buildings():
        print(b['id'], b['name'], b['grid'].stats())
