"""One shared, replayable audit of the *decoded* model. No model-supplied pass bits."""
from __future__ import annotations

from pathlib import Path
import hashlib
import json
import numpy as np

from . import audit, mobility, render
from .grid import Grid, parse_state


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def _registry(g, plan):
    items = plan['buildings']
    if isinstance(items, dict):
        items = [dict(name=n, box=b) for n, b in items.items()]
    if not items:
        raise ValueError('请登记所有主体建筑的名称和范围')
    names, boxes = set(), set()
    for item in items:
        name, box = item['name'].strip(), tuple(item['box'])
        if not name or name in names or box in boxes or len(box) != 6:
            raise ValueError(f'建筑登记为空或重复: {name}')
        names.add(name)
        boxes.add(box)
        a,b,c,d,e,f = box
        if not (0 <= a <= b < g.X and 0 <= c < d < g.Y and 0 <= e <= f < g.Z):
            raise ValueError(f'{name}: 建筑范围越界或无高度')
        band = item.get('footprint_y', [c,d])
        lo,hi = (band,band) if isinstance(band,int) else band
        if not c <= lo <= hi <= d:
            raise ValueError(f'{name}: footprint_y 必须在建筑范围内')
        # Exclude empty, pavement-only and token registrations from density evidence.
        sub = g.blocks[c:d+1, a:b+1, e:f+1]
        if (sub != 0).any(axis=(1,2)).sum() < 3 or (sub != 0).any(axis=0).sum() < 16:
            raise ValueError(f'{name}: 不足三层方块或 16 列，不算主建筑')
    return items


def _in_box(point, box):
    x,y,z = point
    a,b,c,d,e,f = box
    return a <= x <= b and c <= y <= d and e <= z <= f


def brief_id(brief, size, version, interior):
    """Hash the approved brief, not transient model text. No global prompt storage."""
    if not isinstance(brief,str) or not brief.strip():
        raise ValueError('需要原提示词与确认条件，不能为空')
    key = [' '.join(brief.split()), list(size), version, interior]
    return hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest()


def indicators(checks, plan):
    by_id = {c['id']:c.get('data',{}) for c in checks}
    geo, dens = by_id['E9'], by_id['E10']
    return dict(buildings=geo['main_buildings'], coverage=dens['built_ratio'],
                portals=len({tuple(p) for p in plan.get('portals',[])}), destinations=len({tuple(t) for t in plan.get('targets',[])}),
                levels=len({p[1] for p in plan.get('targets',[])}),
                longest_wall=max((r['flat_wall_run'] for r in geo['buildings']),default=0))


def baseline_from(report):
    """Pin only explicitly selected, previously passed projects; never learn from drafts."""
    if report.get('schema') != 'mcgen/2' or report.get('ok') is not True:
        raise ValueError('基准必须来自通过的新版审计')
    plan = report['plan']
    if not report['checks'] or any(c.get('ok') is not True for c in report['checks']):
        raise ValueError('基准中有未通过的检查')
    return dict(brief_id=plan['brief_id'], source_sha256=report['sha256'],
                metrics=indicators(report['checks'],plan))


def _compare(checks,plan):
    base = plan['baseline']
    if base['brief_id'] != plan['brief_id']:
        raise ValueError('基准与本次提示词、版本、尺寸或内饰不匹配；不应跨题套用')
    current = indicators(checks,plan)
    regressions = []
    for field, value in current.items():
        threshold = base['metrics'][field]
        if (value > threshold if field == 'longest_wall' else value < threshold):
            regressions.append(dict(metric=field, reference=threshold, actual=value))
    return dict(reference=base, actual=current, problems=len(regressions), samples=regressions)


def _decorations(g):
    """Connectivity alone misses a carpet touching a wall or on a lower slab."""
    props = [parse_state(s) for s in g.palette]
    kinds = np.array([n.endswith(('_carpet','_candle',':candle',':flower_pot',':lantern',':soul_lantern'))
                      or ':potted_' in n for n,_ in props])
    errors, count = [], 0
    for y,x,z in np.argwhere(kinds[g.blocks]):
        y,x,z = int(y),int(x),int(z)
        name,p = props[g.blocks[y,x,z]]
        hanging = name.endswith('lantern') and p.get('hanging') == 'true'
        other = y + (1 if hanging else -1)
        if not hanging and y == 0:
            continue
        base, state = props[g.blocks[other,x,z]] if other < g.Y else ('minecraft:air', {})
        unsupported = base in audit.NON_SUPPORT_BASES or base.endswith((':cave_air',':void_air'))
        if base.endswith('_slab'):
            unsupported |= state.get('type','bottom') == ('top' if hanging else 'bottom')
        if not hanging and base.endswith(('_stairs','_trapdoor')):
            unsupported |= state.get('half','bottom') != 'top' or state.get('open') == 'true'
        if unsupported:
            count += 1
            if len(errors) < 10:
                errors.append(dict(kind='unsupported_decor', pos=[x,y,z], block=name, support=base))
    return count, errors


def entry_axes(g, axes):
    """Measure straight, level ceremonial approaches. A side detour isn't a front door."""
    if not isinstance(axes,list) or not axes:
        raise ValueError('entry_axes 需逐条登记主入口直线段')
    profiles = [audit._classify_state(s) for s in g.palette]
    passable = np.array([p[0] and parse_state(s)[0] not in ('minecraft:water','minecraft:bubble_column')
                         for p,s in zip(profiles,g.palette)])
    support = np.array([p[1] > 0 for p in profiles])
    problems = []
    for item in axes:
        name = item['name']
        direction = item['along']
        width, y = item['width'], item['feet_y']
        start, end = item['span']
        lo, hi = item['opening']
        if direction not in ('x','z') or any(type(n) is not int for n in (width,y,start,end,lo,hi)):
            raise ValueError('入口轴线需指定 x/z 方向和整格坐标')
        # Orient as [height, transverse, longitudinal] for either direction.
        blocks = g.blocks if direction == 'z' else g.blocks.transpose(0,2,1)
        if not (1 <= y < g.Y-1 and 0 <= start < end < blocks.shape[2] and
                0 <= lo <= hi < blocks.shape[1] and 1 <= width <= hi-lo+1):
            raise ValueError(f'{name}：入口坐标越界或登记净宽超过门洞')
        center = (lo+hi)/2
        left = (lo+hi-width+1)//2
        right = lo+hi-left
        strip = blocks[y-1:y+2,left:right+1,start:end+1]
        ok = support[strip[0]] & passable[strip[1:]].all(axis=0)
        if not ok.all():
            u,v = np.argwhere(~ok)[0]
            x,z = int(left+u),int(start+v)
            if direction=='x': x,z=z,x
            problems.append(dict(name=name,issue='主通道断路、缺地板或净空不足',at=[x,y,z],blocked=int((~ok).sum())))
        # Probe a real stripe or pair of borders at the stated cross-section.
        if 'stripe' in item:
            section, material = item['stripe']
            if type(section) is not int or not start<=section<=end:
                raise ValueError('道路横截面不在轴线段内')
            ids = [i for i,s in enumerate(g.palette) if parse_state(s)[0]==parse_state(material)[0]]
            marks = np.flatnonzero(np.isin(blocks[y-1,:,section],ids))
            marks = marks[(marks>=lo-width)&(marks<=hi+width)]
            mid = float(marks.mean()) if marks.size else None
            if mid is None or abs(mid-center) > .5:
                problems.append(dict(name=name,issue='道路标线缺失或偏离门洞中线',opening=center,road=mid))
    return dict(checked=len(axes),problems=len(problems),samples=problems[:8])


def garden_zones(g, zones):
    """Measure planted grounds per agreed garden, excluding sky and unrelated terrain."""
    if not isinstance(zones,list) or not zones:
        raise ValueError('garden_zones 需要实际约定的园林分区')
    bases = [parse_state(s)[0].split(':')[-1] for s in g.palette]
    grass = np.array([s=='grass_block' for s in bases])
    air = np.array([s in ('air','cave_air','void_air') for s in bases])
    leaves = np.array([s.endswith('_leaves') for s in bases])
    stats, issues = [], []
    for zone in zones:
        name=zone['name']; x,a,z,c=zone['rect']; y=zone['ground_y']
        if any(type(n) is not int for n in (x,a,z,c,y)) or not (0<=x<=a<g.X and 0<=z<=c<g.Z and 0<=y<g.Y-1):
            raise ValueError(f'{name}：园林分区坐标无效')
        area=g.blocks[y:,x:a+1,z:c+1]; lawn=grass[area[0]]
        bare=int((lawn & air[area[1:]].all(axis=0)).sum())
        crowns=int(leaves[area[1:]].any(axis=0).sum())
        row=dict(name=name,grass=int(lawn.sum()),bare=bare,canopy=crowns)
        stats.append(row)
        if zone.get('trees') and not crowns:
            issues.append(dict(**row,issue='约定的树阵或林地无树冠'))
        if row['grass']>=1024 and bare>=.90*row['grass']:
            issues.append(dict(**row,issue='园林区九成以上草地为空，检查缺少的景观层次与路径'))
    return dict(zones=stats,problems=len(issues),samples=issues[:8])


def inspect_model(g, plan, interior=True):
    """Evaluate shared checks. The plan supplies actual design intent, not scores."""
    buildings = _registry(g, plan)
    ground = int(plan['ground_y'])
    checks = []

    def add(key, title, data, ok=None):
        if ok is None:
            ok = data['problems'] == 0
        checks.append(dict(id=key, name=title, ok=bool(ok), data=data,
                           detail=str(data.get('samples',[])[:1])[:220] if not ok else title))

    seeds, targets = plan.get('seeds', []), plan.get('targets', [])
    if interior:
        if len(seeds) != 1 or not targets or seeds[0] in targets:
            raise ValueError('须给出一个室外起点和非空室内目标点，不能用起点替代目标')
        portals = plan.get('portals', [])
        if len({tuple(p) for p in portals}) < len(buildings):
            raise ValueError('每栋主建筑都要登记独立入口净空盒 portals')
        for b in buildings:
            if not any(_in_box(p,b['box']) for p in targets):
                raise ValueError(b['name'] + ': 缺室内目标点')
            if not any(all(p[i] <= b['box'][i+1] and p[i+1] >= b['box'][i]
                           for i in (0,2,4)) for p in portals):
                raise ValueError(b['name'] + ': 入口未与本栋相接')
    allowed = plan.get('allowed_mask')
    if allowed is not None:
        allowed = np.asarray(allowed, dtype=bool)
        if allowed.shape != (g.X,g.Z) or not allowed.any():
            raise ValueError('可建范围须是非空 X×Z 掩码')
    solid = audit.solid_mask(g)
    foundations = []
    for b in buildings:
        x,x1,y,_,z,z1 = b['box']
        # Base layer only: upper eaves and projecting details are not foundations.
        base = solid[y,x:x1+1,z:z1+1]
        bad = base & ~solid[y-1,x:x1+1,z:z1+1] if y else np.zeros_like(base)
        if not base.any() or bad.any():
            foundations.append({'building':b['name'], 'columns':int(base.sum()), 'unsupported':int(bad.sum())})
    add('B1','逐栋基础',dict(problems=len(foundations), samples=foundations))
    roof = audit.mask_for_states(g, plan['roofs'])
    sup = audit.support_audit(g, roof, solid=solid)
    add('B3','指定屋面支承',sup,sup['cells'] > 0 and not sup['unsupported'])
    del roof, solid
    floating = plan.get('floating', [])
    if floating and not plan.get('floating_reason','').strip():
        raise ValueError('浮空主体需注明用户许可与范围')
    if 'floating_anchors' in plan:
        connected = mobility.anchored_attachment(g, floating, plan['floating_anchors'])
    else:
        connected = audit.attachment_audit(g, allow_floating_boxes=floating)
    count, defects = _decorations(g)
    connected['problems'] += count
    connected['samples'] = defects + connected['samples']
    connected['ok'] = not connected['problems']
    add('B5','桌面、挂灯与孤立构件',connected)
    decorative = plan.get('ornaments', [])
    if decorative and not plan.get('ornament_reason','').strip():
        raise ValueError('装饰楼梯需注明位置及用途，不能豁免通行楼梯')
    add('C5','朝向与配对',audit.orientation_audit(g,allow=decorative))
    stairs = audit.stair_audit(g,decorative=decorative)
    add('C7','楼梯净空、梯梁和平台',stairs)
    if stairs['stairs_checked']:
        add('C2','逐踏步核验',dict(checked=stairs['stairs_checked']),not stairs['problems'])
    doors = audit.entrance_audit(g)
    add('C8','门扇比例与标识',doors)
    if interior:
        # Air connectivity alone allows flying. Check destinations and every stair landing
        # from ONE outside seed; no teleports between floors or one-way 3-block drops.
        points = {tuple(t) for t in targets}
        skip = {tuple(p) for p in decorative}
        stair_ids = np.array([parse_state(s)[0].endswith('_stairs') for s in g.palette])
        for y,x,z in np.argwhere(stair_ids[g.blocks]):
            p = int(x),int(y),int(z)
            if p not in skip:
                points.add((p[0],p[1]+1,p[2]))
        route = audit.walkability_audit(g,seeds,sorted(points),max_drop=1)
        good = route['seeds_used'] == 1 and route['unreached'] == 0
        add('C6','室外到各厅及踏步',route,good)
        add('C3','各栋登记目标点可达',dict(rooms=len(targets)),good)
    if plan.get('portals'):
        # Clear passage prisms also cover open arches without any door blocks.
        passable = audit.passable_mask(g)
        blocked = []
        for box in plan['portals']:
            x,a,y,b,z,c = box
            if not (0<=x<=a<g.X and 0<=y<b<g.Y and 0<=z<=c<g.Z) or not passable[y:b+1,x:a+1,z:c+1].all():
                blocked.append(box)
        add('C1','门廊全厚净空',dict(problems=len(blocked),samples=blocked))
    if 'entry_axes' in plan:
        add('C9','主路对齐并直达内厅',entry_axes(g,plan['entry_axes']))
    if 'no_jump_routes' in plan:
        add('C10','指定主路逐格无跳跃通行',mobility.no_jump_routes(g,plan['no_jump_routes']))
    if 'garden_zones' in plan:
        add('E11','约定园林分区与树冠',garden_zones(g,plan['garden_zones']))
    fluid = audit.fluid_containment_audit(g)
    add('D1','流体围护',fluid,not fluid['leaks'])
    geo = audit.building_audit(g,buildings)
    add('E9','逐栋主体与立面',geo,geo['ok'])
    dens = audit.building_density_audit(g,buildings,ground_y=ground,allowed_mask=allowed)
    add('E10','建筑占地和数量',dens,dens['ok'])
    add('E7','场地覆盖（参考）',audit.coverage_audit(g,ground),True)
    metrics = audit.design_metrics(g)
    # Evidence from the file, never a model-assigned numerical beauty score.
    metrics['per_building'] = [{k:b[k] for k in ('name','core_rect_ratio','facade_depths',
                                'flat_wall_run','roof_height_range')} for b in geo['buildings']]
    metrics['missing_colors'] = render.missing_colors(g.palette, plan.get('colors'))
    add('E8','实测设计指标（不代替看图）',metrics,geo['ok'] and not metrics['missing_colors'])
    if 'baseline' in plan:
        add('REF','同题指定基准对比',_compare(checks,plan))
    return checks


def replay(lite, fmt, plan, interior):
    if not fmt['ok'] or fmt['summary']['region_count'] != 1:
        raise ValueError('统一复核需要格式正确的单区域主文件')
    if fmt['summary']['data_version'] != plan['data_version'] or list(fmt['enclosing_size']) != plan['size']:
        raise ValueError('确认版本或尺寸与成品不一致')
    g = Grid.from_litematic(lite)
    checks = inspect_model(g,plan,interior)
    if digest(lite) != fmt['sha256']:
        raise ValueError('检查期间主文件发生变化')
    return checks


def store(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
