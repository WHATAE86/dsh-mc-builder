"""Offline player-height contact sheet, not an in-game run or an aesthetic verdict.

--stops accepts [{"name":"入口","feet":[16,5,3],"target":[16,7,11]}].
Feet are C6 integer cells; target is a world point. With --previous the current
half of the previous sheet is reused on the left, never a guessed re-render.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

from mcgen import Grid, audit, quality, render, validate_litematic


SCHEMA = 'mcgen/tour/1'
REPORT, IMAGE = '巡检.json', '巡检.png'
WIDTH, HEIGHT, GAP, LABEL = 304, 180, 8, 26
CAMERA = dict(width=WIDTH, height=HEIGHT, fov=70, max_dist=96)
MAX_STOPS = 8  # C6 returns all failures up to 20 targets, so one BFS suffices.


def _load(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024**2:
        raise ValueError(f'文件缺失、链接或过大：{path.name}')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def _source(folder):
    path = folder / '审计报告.json'
    report = _load(path)
    if report.get('schema') != 'mcgen/2':
        raise ValueError('请提供 mcgen/2 交付审计报告')
    # After moving a delivery, the recorded absolute path is often obsolete.
    name = Path(report['file'].replace('\\', '/')).name
    lite = folder / name
    if lite.suffix != '.litematic' or ':' in name or lite.is_symlink() or not lite.is_file():
        raise ValueError('审计报告所指的同目录主投影缺失或不合法')
    plan = report['plan']
    fmt = validate_litematic(lite, data_version=plan['data_version'], expected_size=plan['size'])
    if not fmt['ok'] or fmt['summary']['region_count'] != 1 or fmt['sha256'] != report['sha256']:
        raise ValueError('主投影格式、版本、尺寸或 SHA256 与审计报告不符')
    g = Grid.from_litematic(lite)
    buildings = quality._registry(g, plan)
    if not 0 <= plan['ground_y'] < g.Y:
        raise ValueError('ground_y 越界')
    return g, plan, buildings, lite, fmt['sha256'], quality.digest(path)


def _point(p, *, cell=False):
    types = (int,) if cell else (int, float)
    if (not isinstance(p, (list, tuple)) or len(p) != 3 or
            not all(type(v) in types and -30_000_000 <= v <= 30_000_000 for v in p)):
        raise ValueError('脚点须为三个整数，目标须为三个有限坐标')
    return list(p)


def _specs(data):
    if isinstance(data, (Path, str)):
        data = _load(Path(data))
    if isinstance(data, dict):
        data = data['stops']
    if not isinstance(data, list) or not 1 <= len(data) <= MAX_STOPS:
        raise ValueError(f'需要 1–{MAX_STOPS} 个站点')
    result = []
    for i, s in enumerate(data, 1):
        name = s.get('name', f'#{i}')
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or not name.isprintable():
            raise ValueError('机位名须为 1–80 个可打印字符')
        result.append(dict(name=name, feet=_point(s['feet'], cell=True), target=_point(s['target'])))
    if len({(tuple(s['feet']), tuple(s['target'])) for s in result}) != len(result):
        raise ValueError('重复机位')
    return result


def _floor(g, feet):
    x, y, z = feet
    if not g.in_bounds(x, y - 1, z):
        return 0, False
    # Use the same palette rules (including slabs and doors) as the walking BFS.
    def profile(level):
        return audit._classify_state(g.palette[g.blocks[level, x, z]])
    height = profile(y - 1)[1]
    clear = y + 1 < g.Y and profile(y)[0] and profile(y + 1)[0]
    return height, clear


def _outside(g, plan, building):
    """Sample at ground level just beyond the four facades, never on a roof."""
    a, b, _, _, c, d = building['box']
    x, z = (a + b) // 2, (c + d) // 2
    ground = plan['ground_y']
    for dist in (12, 7, 4, 2):
        for u, v in ((x, c-dist), (a-dist, z), (x, d+dist), (b+dist, z)):
            for y in (ground+1, ground+2, ground, ground+3):
                point = [u, y, v]
                if all(_floor(g, point)):
                    yield point


def _center(box):
    return [(lo+hi+1)/2 for lo, hi in zip(box[::2], box[1::2])]


def _sample(g, plan, buildings, seed):
    portals = plan.get('portals', [])
    targets = [_point(t, cell=True) for t in plan.get('targets', [])]
    if plan.get('interior') and not (portals and targets):
        raise ValueError('内饰项目须登记入口和室内目标')
    main = buildings[0]
    entry = _center(min(portals, key=lambda p: math.dist(seed, _center(p)))) if portals else _center(main['box'])
    stops = [dict(name='入口' if portals else '起点', feet=seed, target=entry)]
    if targets:
        first = min(targets, key=lambda t: math.dist(t, entry))
        far = max(targets, key=lambda t: math.dist(t, first) if t[1] == first[1] else -1)
        high = max(targets, key=lambda t: t[1])
        for label, p in [('门厅', first), ('室内', far), ('高层', high)]:
            if any(s['feet'] == p for s in stops):
                continue
            home = next((b for b in buildings if quality._in_box(p, b['box'])), main)
            x, _, z = _center(home['box'])
            if math.hypot(x-p[0]-.5, z-p[2]-.5) < 1:
                x, z = entry[0], entry[2]
            stops.append(dict(name=label, feet=p, target=[x, p[1]+1.45, z]))
    # Consider multiple approaches in a single walking audit. A standable ledge
    # on an isolated cliff is not a valid automatic viewpoint.
    landmark = max(buildings, key=lambda b: b['box'][3])
    for b in ([landmark] if landmark == main else [landmark, main]):
        target = _center(b['box'])
        choices = [p for p in _outside(g,plan,b) if all(p!=s['feet'] for s in stops)][:5]
        feet = choices[0] if choices else seed
        if not any(s['feet'] == feet and s['target'] == target for s in stops):
            stops.append(dict(name='地标 · '+b['name'][:64], feet=feet, target=target, alternatives=choices[1:]))
    checked = _specs(stops)
    for point,raw in zip(checked,stops):
        if raw.get('alternatives'):point['alternatives']=raw['alternatives']
    return checked


def _inspect(g, seed, specs, old):
    points = [s['feet'] for s in specs]
    points.extend(p for s in specs for p in s.get('alternatives',[]))
    route = audit.walkability_audit(g, [seed], points, max_drop=1)
    failed = {tuple(row['target']) for row in route['samples']}
    if len(points)>len(specs):
        for s in specs:
            choices=s.pop('alternatives',[])
            if tuple(s['feet']) in failed:
                s['feet']=next((p for p in choices if tuple(p) not in failed),s['feet'])
        missed=[s['feet'] for s in specs if tuple(s['feet']) in failed]
        route.update(targets=len(specs),reached_targets=len(specs)-len(missed),unreached=len(missed),
                     samples=[r for r in route['samples'] if r['target'] in missed])
    valid_seed = all(_floor(g, seed)) and route['seeds_used'] == 1
    for i, s in enumerate(specs):
        x, y, z = s['feet']
        height, clear = _floor(g, s['feet'])
        eye = [x+.5, round(y-1+(height or 1)+1.62, 5), z+.5]
        fixed = old['stops'][i]['eye'] if old else eye
        if math.dist(fixed, s['target']) < 1e-8:
            raise ValueError('目标不能与眼位重合')
        reached = valid_seed and tuple(s['feet']) not in failed
        issues = []
        if not height:
            issues.append('脚下无支撑或越界')
        if not clear:
            issues.append('两格净空不足或越界')
        if not reached:
            issues.append('从起点不可达' if valid_seed else '起点无效')
        if fixed != eye:
            issues.append('支撑面改变，原眼位已不符合站立高度')
        s.update(eye=fixed, supported=bool(height), clearance=clear, reachable=reached,
                 ok=not issues, issues=issues)
    return route


def _repeat(g, building):
    """Longest repeated exterior profile: same visible depth AND block states."""
    a, b, y, top, c, d = building['box']
    band = g.blocks[y+1:top+1, a:b+1, c:d+1]
    best = None
    for side, wall in [('北', band), ('南', band[:,:,::-1]),
                       ('西', band.transpose(0,2,1)), ('东', band.transpose(0,2,1)[:,:,::-1])]:
        if wall.shape[1] < 24:
            continue
        depth = (wall != 0).argmax(axis=2)
        state = np.take_along_axis(wall, depth[...,None], axis=2)[...,0]
        tall = (state != 0).sum(axis=0) >= 3
        for period in range(1, 9):
            same = tall[period:] & (depth[:,period:] == depth[:,:-period]).all(axis=0)
            same &= (state[:,period:] == state[:,:-period]).all(axis=0)
            edges = np.flatnonzero(np.diff(np.r_[False, same, False]))
            if not len(edges):
                continue
            lengths = edges[1::2] - edges[::2] + period
            i = int(lengths.argmax())
            length = int(lengths[i])
            if length >= max(24, period*3) and (not best or length > best['length']):
                start = (a if side in '北南' else c) + int(edges[2*i])
                best = dict(name=building['name'], side=side, start=start, period=period, length=length)
    return best


def _metrics(g, buildings, plan):
    ground, allowed = plan['ground_y'], plan.get('allowed_mask')
    geo = audit.building_audit(g, buildings)
    density = audit.building_density_audit(g, buildings, ground_y=ground, allowed_mask=allowed)
    repeats = [r for b in buildings if (r := _repeat(g, b))]
    # Count genuinely clear ground, not void columns, roofs or off-site areas.
    bare = (g.blocks[ground] != 0) & ~(g.blocks[ground+1:] != 0).any(axis=0)
    if allowed is not None:
        bare &= np.asarray(allowed, dtype=bool)
    patch = None
    if min(bare.shape) >= 32:
        sums = np.pad(bare, ((1,0), (1,0))).cumsum(0).cumsum(1)
        areas = sums[32:,32:] - sums[:-32,32:] - sums[32:,:-32] + sums[:-32,:-32]
        x, z = map(int, np.unravel_index(areas.argmax(), areas.shape))
        patch = dict(rect=[x, x+31, z, z+31], clear=int(areas[x,z]))
    metrics = dict(land_area=density['land_area'], built_area=density['built_area'],
                   built_ratio=density['built_ratio'], clear_ground=int(bare.sum()), clearest_32=patch,
                   longest_wall=max(b['flat_wall_run'] for b in geo['buildings']),
                   repetitive_pairs=geo['repetitive_pairs'], repeated_facades=repeats,
                   detail=audit.design_metrics(g))
    suggestions = [f"{r['name']} {r['side']}面连续 {r['length']} 格以 {r['period']} 格为周期重复，核对窗洞、檐口与功能分段。"
                   for r in repeats[:4]]
    if patch and patch['clear'] >= .9*1024:
        suggestions.append(f"{patch['rect']} 内 {patch['clear']}/1024 格地面上方全空，核对留白用途；保留指定广场和禁建区。")
    if density['shortfall_area']:
        suggestions.append(f"建筑占地 {density['built_ratio']:.1%}，距 E10 参考值差 {density['shortfall_area']} 格，核对用地分配。")
    suggestions += [s['detail'] for s in geo['samples'] if s['kind'] in
                    ('flat_wall', 'flat_facade', 'repetitive_building_shape')][:4]
    return metrics, suggestions


def _tile(i, comparison, left=False):
    row, col = (i, int(not left)) if comparison else divmod(i, 2)
    x = GAP + col*(WIDTH+GAP)
    y = GAP + row*(HEIGHT+LABEL+GAP)
    return x, y, x+WIDTH, y+HEIGHT+LABEL


def _size(report):
    count = len(report['stops'])
    comparison = bool(report['previous'])
    return ((WIDTH+GAP)*(2 if comparison or count > 1 else 1)+GAP,
            _tile(count-1, comparison)[3]+GAP)


def _stamp(report):
    # Bind the exact camera list and source identifiers to the actual sheet.
    data = json.dumps({k:v for k,v in report.items() if k != 'image_sha256'},
                      sort_keys=True, allow_nan=False, separators=(',', ':'))
    return hashlib.sha256(data.encode()).hexdigest()


def _previous(folder):
    old = _load(folder / REPORT)
    image = folder / IMAGE
    if (old.get('schema') != SCHEMA or old['camera'] != CAMERA or image.is_symlink()
            or quality.digest(image) != old['image_sha256']):
        raise ValueError('旧巡检版本、相机参数或图片摘要不符')
    _specs(old)
    with Image.open(image) as sheet:
        if sheet.size != _size(old) or sheet.info.get('tour') != _stamp(old):
            raise ValueError('旧巡检图与报告机位不匹配')
        return old, sheet.convert('RGB')


def _sheet(g, plan, report, old, before, tmp):
    sheet = Image.new('RGB', _size(report), '#101d29')
    draw = ImageDraw.Draw(sheet)
    font = None
    for face in ('msyh.ttc', 'NotoSansCJK-Regular.ttc', 'PingFang.ttc'):
        try:
            font = ImageFont.truetype(face, 13)
            break
        except OSError:
            pass
    for i, s in enumerate(report['stops']):
        if old:
            # Only the latest view is copied, even for a chain of comparisons.
            crop = before.crop(_tile(i, bool(old['previous'])))
            left = _tile(i, True, left=True)
            sheet.paste(crop, left)
            draw.rectangle((left[0],left[1],left[0]+49,left[1]+20), fill='#3b4a59')
            draw.text((left[0]+5,left[1]+2), '前版' if font else 'BEFORE', font=font)
        x, y, _, bottom = _tile(i, bool(old))
        if s['supported'] and s['clearance']:
            render.render_perspective(g, tmp/'frame.png', eye=s['eye'], target=s['target'],
                                      colors=plan.get('colors'), **CAMERA)
            with Image.open(tmp/'frame.png') as frame:
                sheet.paste(frame, (x,y))
        else:
            draw.text((x+18, y+72), s['issues'][0] if font else 'INVALID STANCE', font=font, fill='#ffb090')
        if old:
            draw.rectangle((x,y,x+49,y+20), fill='#10645b')
            draw.text((x+5,y+2), '本版' if font else 'NOW', font=font)
        label = s['name'][:10] if font else 'VIEW'
        status = ('离线' if font else 'OFFLINE') if s['ok'] else 'CHECK'
        draw.text((x+2, bottom-21), f"{i+1:02}  {label}   {s['feet']}   {status}",
                  font=font, fill='#95edce' if s['ok'] else '#ffb090')
    meta = PngImagePlugin.PngInfo()
    meta.add_text('tour', _stamp(report))
    sheet.save(tmp/IMAGE, pnginfo=meta)


def tour(delivery, out, *, stops=None, previous=None, replace=False):
    folder, out = Path(delivery).resolve(), Path(out).resolve()
    if previous is not None and Path(previous).resolve() == out:
        raise ValueError('不得覆盖对照用的旧巡检')
    if any((out/name).is_symlink() or (out/name).exists() for name in (REPORT, IMAGE)):
        if not replace:
            raise ValueError('巡检结果已存在，请使用新目录或 --replace')
        _previous(out)  # Refuse to overwrite unrelated files or broken evidence.
    g, plan, buildings, lite, sha, audit_sha = _source(folder)
    old, before = _previous(Path(previous)) if previous is not None else (None, None)
    if old and old['size'] != plan['size']:
        raise ValueError('旧巡检与本次投影尺寸不同，不能直接对照')
    specs = _specs(stops) if stops is not None else None
    if old:
        if specs and specs != _specs(old):
            raise ValueError('对照须复用旧巡检的全部机位')
        specs = _specs(old)
    seeds = plan.get('seeds', [])
    if len(seeds) == 1:
        seed = _point(seeds[0], cell=True)
    elif seeds or plan.get('interior'):
        raise ValueError('需要唯一室外起点')
    else:
        seed = next(_outside(g, plan, buildings[0]), specs[0]['feet'] if specs else None)
        if seed is None:
            raise ValueError('未找到室外站点，请登记起点或指定 --stops')
    if not specs:
        specs = _sample(g, plan, buildings, seed)
    route = _inspect(g, seed, specs, old)
    metrics, suggestions = _metrics(g, buildings, plan)
    report = dict(schema=SCHEMA, sha256=sha, audit_sha256=audit_sha, size=plan['size'],
                  mode='compare' if old else 'explicit' if stops is not None else 'auto',
                  camera=CAMERA, seed=seed, stops=specs, route=route, metrics=metrics,
                  previous={k:old[k] for k in ('sha256', 'image_sha256')} if old else None,
                  suggestions=suggestions, ok=all(s['ok'] for s in specs),
                  note='离线方块近似，非游戏实测。ok 只表示数据与机位有效，不代替审美或交付验收。')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as work:
        tmp = Path(work)
        _sheet(g, plan, report, old, before, tmp)
        report['image_sha256'] = quality.digest(tmp/IMAGE)
        quality.store(tmp/REPORT, report)
        if quality.digest(lite) != sha or quality.digest(folder/'审计报告.json') != audit_sha:
            raise ValueError('巡检期间交付文件已改变，请重算')
        for name in (IMAGE, REPORT):
            (tmp/name).replace(out/name)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='从交付主投影生成玩家眼高巡检（离线近似，非游戏实测）')
    parser.add_argument('--delivery', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--stops', type=Path, help='1–8 站 JSON 数组；每站含 name、feet 和 target')
    parser.add_argument('--previous', type=Path, help='旧巡检目录，固定机位，左旧右新')
    parser.add_argument('--replace', action='store_true', help='仅覆盖输出目录内原有的本工具结果')
    args = parser.parse_args(argv)
    try:
        report = tour(**vars(args))
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(ok=report['ok'], sha256=report['sha256'], stops=len(report['stops']),
                          report=str(args.out/REPORT), image=str(args.out/IMAGE)), ensure_ascii=False))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
