"""Fine joinery and masonry for the optional detailed parameter set.

All ornament stays inside the original footprint. Sources are generated
locally; nothing is imported or executed from the data library.
"""
from .grid import Grid


def slab(base, top=False):
    return f"{base}_slab[type={'top' if top else 'bottom'},waterlogged=false]"


def stair(base, facing, top=False):
    return f"{base}_stairs[facing={facing},half={'top' if top else 'bottom'},shape=straight,waterlogged=false]"


def fence(base, links=''):
    sides = ','.join(f'{d}={str(d[0] in links).lower()}' for d in ('east','north','south','west'))
    return f'{base}_fence[{sides},waterlogged=false]'


LAMP = 'lantern[hanging=false,waterlogged=false]'
PENDANT = 'lantern[hanging=true,waterlogged=false]'
GILT = 'chiseled_sandstone'
GLOW = 'copper_bulb[lit=true,powered=false]'
CAP = 'chiseled_stone_bricks'


def flight(p, g):
    if not p['rail']: return g
    w, steps, tread = g.X, p['steps'], p['tread']
    stone = not p['material'].endswith('planks')
    trim = 'smooth_quartz' if stone else 'dark_oak'
    for x in (0,w-1):
        for i in range(steps):
            z = i*tread
            if i % 3 == 0:
                g.put(x, i+1, z, GLOW if i % 6 == 0 else CAP if stone else 'stripped_spruce_log[axis=y]')
            if i < steps-1:
                g.put(x,i+3,z+tread-1,slab(trim))
            if tread > 1 and i > 1 and p['stringer']:
                g.put(x,i-2,z,slab(trim,True))
        if p['landing']:
            z = g.Z-1
            g.put(x,steps,z,GLOW)
            g.put(x,steps+1,z,slab(trim))
            for y in range(1,steps-1):
                g.put(x,y,z,'quartz_pillar[axis=y]' if stone else 'stripped_spruce_log[axis=y]')
    return g


def arch(p, g):
    if p['height'] < 6 or p['width'] < 4: return g
    w,h,d = g.X,g.Y,g.Z
    cap = p['height']+1
    pale = 'smooth_quartz' if p['open'] else 'deepslate_brick'
    for z, face in ((0,'south'),(d-1,'north')):
        for x in (0,w-1):
            g.put(x,1,z,CAP)
            g.fill(x,x,2,cap-4,z,z,'quartz_pillar[axis=y]' if p['open'] else 'polished_basalt[axis=y]')
            g.put(x,cap-3,z,GLOW)
            g.put(x,cap-2,z,p['accent'])
            g.put(x,cap-1,z,stair(pale,face,True))
        for x in range(w):
            g.put(x,cap,z,slab(pale))
            if x in (0,w-1): g.put(x,cap,z,CAP if p['open'] else p['accent'])
        for x in (1,w-2):
            y = next(y for y in range(1,cap+1) if g.blocks[y,x,z])
            g.put(x,y,z,stair(pale,'west' if x==1 else 'east',True))
        if p['keystone']:
            for x in {(w-1)//2,w//2}:
                g.put(x,cap,z,GILT)
                g.put(x,h-1,z,slab(pale))
    for x in (0,w-1):
        for z in range(1,d-1):
            g.put(x,1,z,p['accent'])
            g.put(x,cap-2,z,p['accent'])
    if not p['open']:
        for x in range(1,w-1):
            z = 1+p['depth']//2
            for y in range(1,cap-1):
                if g.get(x,y,z).endswith(':tinted_glass'):
                    if x in (1,w-2): state='dark_oak_planks'
                    elif y==4: state='orange_stained_glass'
                    else: state='cyan_stained_glass'
                    g.put(x,y,z,state)
    return g


def bay(p, g):
    if not p['sill'] or g.X < 6 or g.Y < 7: return g
    w,h,z=g.X,g.Y,g.Z-1
    for x in range(w):
        g.put(x,0,z,slab('spruce',True))
        g.put(x,h-2,z-1,slab('dark_oak') if x in (0,w-1) else stair('dark_oak','north'))
    for x in (1,w-2):
        g.put(x,0,z,CAP)
        g.put(x,1,z,'potted_fern')
        g.put(x,h-3,z-1,GLOW)
        for y in range(2,h-3): g.put(x,y,z-1,'stripped_spruce_log[axis=y]')
    for x in range(2,w-2):
        if x != w//2:
            g.put(x,2,z-1,'orange_stained_glass')
    return g


def desk(p, g):
    h,z=p['height'],g.Z-1
    if g.X < 5 or g.Z < 3: return g
    for x in range(1,g.X-1):
        g.put(x,h+2,z,'bookshelf')
        g.put(x,h+3,z,slab('dark_oak'))
        g.put(x,h,0,slab('spruce',True))
    if p['drawers']:
        for y in range(h): g.put(0,y,0,'barrel[facing=north,open=false]')
    g.put(0,h+1,0,'potted_fern')
    g.put(g.X//2,h+1,0,'lectern[facing=north,has_book=false,powered=false]')
    if p['lamp']:
        g.put(g.X-1,h+2,0,fence('dark_oak'))
        g.put(g.X-1,h+3,0,GLOW)
    return g


def lamp(p,g):
    if not p['base'] or not p['double'] or p['arm'] < 2: return g
    x,z,h=g.X//2,g.Z//2,p['height']
    for dx in (-1,0,1):
        for dz in (-1,0,1):
            if dx or dz: g.put(x+dx,0,z+dz,slab('stone_brick'))
    g.put(x,0,z,CAP);g.put(x,1,z,GILT)
    for y in range(2,h-1): g.put(x,y,z,fence('dark_oak'))
    g.put(x,h+1,z,'gold_block');g.put(x,h+2,z,slab('dark_prismarine'))
    for side in (-1,1):
        end=x+side*p['arm']
        g.put(end,h+1,z,slab('dark_prismarine'))
        g.put(x+side,h-1,z,stair('dark_prismarine','east' if side<0 else 'west',True))
    return g


def tree(p,g):
    if not p['planter'] or p['height'] < 6: return g
    c=g.X//2
    for x in range(g.X):
        for z in range(g.Z):
            if max(abs(x-c),abs(z-c)) == c:
                corner = min(abs(x-c),abs(z-c)) == c
                g.put(x,1,z,CAP if corner else slab('smooth_quartz'))
                if corner: g.put(x,2,z,LAMP)
            elif g.get(x,1,z)=='minecraft:air' and (x+2*z)%4==0:
                g.put(x,0,z,'grass_block');g.put(x,1,z,'allium' if x%2 else 'azure_bluet')
    for y in range(1,p['height']-1):
        for x,z in ((c,c),(c-1,c),(c+1,c),(c,c-1),(c,c+1)):
            if g.get(x,y,z).endswith(':'+p['trunk']) and p['trunk']=='oak_planks':
                g.put(x,y,z,'oak_log[axis=y]')
    for y in range(p['height']-2,g.Y):
        for x in range(g.X):
            for z in range(g.Z):
                if g.get(x,y,z).endswith(':red_concrete'): g.put(x,y,z,'pink_wool')
    return g


def bridge(p,g):
    for x in range(1,g.X-1):
        y=max(j for j in range(g.Y) if g.blocks[j,x,1])
        for z in (0,g.Z-1):
            if p['posts'] and (x-1)%3==0:
                g.put(x,y+1,z,GLOW)
                g.put(x,y+2,z,slab('stone_brick'))
            else:
                g.put(x,y+1,z,fence('spruce','ew'))
    for x in (0,g.X-1):
        for z in (0,g.Z-1):
            g.put(x,1,z,CAP);g.put(x,2,z,LAMP)
    return g


def wall(p,g):
    if p['height']<5 or g.Z<5: return g
    h=p['height']
    for x in range(g.X):
        for z in (0,g.Z-1):
            if g.blocks[1,x,z]:
                top=max(y for y in range(h) if g.blocks[y,x,z])
                g.put(x,0,z,CAP);g.put(x,top-1,z,GLOW)
                g.put(x,top,z,stair('stone_brick','south' if z==0 else 'north'))
                for y in range(1,top-1):g.put(x,y,z,'polished_andesite')
            else:
                plane=2 if z==0 else g.Z-3
                g.put(x,0,plane,'mossy_stone_bricks' if x%3 else CAP)
                if x%2: g.put(x,h,plane,'polished_deepslate')
    return g


def screen(p,g):
    w,h=g.X,g.Y
    for z in range(g.Z):
        for x in range(w):
            g.put(x,h-1,z,slab('dark_oak') if x not in (0,w-1) else p['inlay'])
            g.put(x,0,z,'polished_blackstone' if x%2 else CAP)
            if x in (0,w-1):
                g.put(x,1,z,GILT);g.put(x,h-2,z,GILT)
                continue
            for y in range(2,h-2):
                dx,dy=abs(x-(w-1)/2),abs(y-(h-1)/2)
                if p['pattern']=='lattice':
                    state = p['inlay'] if (x+y)%4==0 or (x-y)%4==0 else 'orange_stained_glass'
                    if x==w//2 and y==h//2:state='shroomlight'
                elif p['pattern']=='sunburst':
                    state = 'light_blue_stained_glass' if z else 'cyan_terracotta'
                    if dx+dy<2: state='shroomlight'
                    elif dx+dy<3: state='gold_block'
                    elif dx==0 or dy<1 or dx==dy-.5:state=p['inlay']
                else: continue
                g.put(x,y,z,state)
    return g


def refine(kind,p,g: Grid) -> Grid:
    if kind in ('watch_tower','pavilion','gable_roof'):
        from .meridian_spires import refine as landmark
        return landmark(kind,p,g)
    return {'stairs':flight,'arch_gate':arch,'bay_window':bay,'study_desk':desk,
            'lantern_post':lamp,'courtyard_tree':tree,'footbridge':bridge,
            'buttress_wall':wall,'altar_screen':screen}[kind](p,g)
