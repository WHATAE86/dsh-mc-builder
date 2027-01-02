"""Draw an approved site plan and optionally compare an unmodified full projection.

Zero-based inclusive block coordinates. A boundary clips the site, then zones
paint in list order. Reserve, forbidden and sky are protected even under later
strokes. ground_y (-1 = no substrate) is the highest allowed block outside the
boundary and the default protected cap. max_y is absolute, not a storey count.
An interface's at is the feet cell on the `from` side, touching `to` face-on.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

from mcgen import audit, quality, read_litematic


KINDS = {
    'building': ('Building', '#ce8057'), 'road': ('Road / bridge', '#eac276'),
    'garden': ('Garden', '#8ec694'), 'nature': ('Nature', '#47887c'),
    'reserve': ('Reserve', '#f8f6eb'), 'forbidden': ('No build', '#b37794'),
    'sky': ('Sky', '#9acfe7'),
}
PROTECTED = ('reserve', 'forbidden', 'sky')
SCHEMA = 'mcgen/site-1'


def _text(value, field):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 128:
        raise ValueError(f'{field} 需为非空短文本')
    return value


def _point(value, bounds, field):
    if (not isinstance(value, list) or len(value) != len(bounds) or
            any(type(n) is not int or not 0 <= n < end for n, end in zip(value, bounds))):
        raise ValueError(f'{field} 必须提供范围内的 {len(bounds)} 个整数')
    return tuple(value)


def _shape(zone, size):
    x, z = size
    if ('rect' in zone) == ('polygon' in zone):
        raise ValueError('rect、polygon 必须且只能提供一个')
    image = Image.new('L', size)
    draw = ImageDraw.Draw(image)
    if 'rect' in zone:
        a, b, c, d = _point(zone['rect'], (x, x, z, z), 'rect')
        if a > b or c > d:
            raise ValueError('rect 需依次为 x0,x1,z0,z1，起点不能大于终点')
        draw.rectangle((a, c, b, d), fill=1)
    else:
        poly = zone['polygon']
        if not isinstance(poly, list) or not 3 <= len(poly) <= 4096:
            raise ValueError('polygon/boundary 需 3–4096 个 [x,z] 顶点')
        pts = [_point(p, size, 'polygon/boundary') for p in poly]
        if not sum(a*d-b*c for (a,b), (c,d) in zip(pts, pts[1:] + pts[:1])):
            raise ValueError('多边形无有效面积')
        draw.polygon(pts, fill=1)
    return np.asarray(image, dtype=bool)


def _interfaces(items, owners, report):
    if not isinstance(items, list) or len(items) > 1024:
        raise ValueError('interfaces 需为数组，最多 1024 项')
    zones = {z['id']: z for z in report['zones']}
    X, Y, Z = report['size']
    lines = {}
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError('接口必须为对象')
        a, b = (zones.get(_text(item.get(k), k)) for k in ('from', 'to'))
        if not a or not b or a is b or 'road' not in (a['kind'], b['kind']) or any(
                zone['kind'] in PROTECTED for zone in (a, b)):
            raise ValueError(f'接口 {i} 需要不同的可施工分区，至少一端是 road')
        x, y, z = _point(item.get('at'), (X, Y, Z), 'at')
        axis = item.get('axis')
        if axis not in ('x', 'z', None) or not 1 <= y < Y - 1:
            raise ValueError(f'接口 {i} 需要 x/z 通行方向及可容纳地面和净空的脚位')
        near = [(u, v, along) for u, v, along in
                ((x-1,z,'x'), (x+1,z,'x'), (x,z-1,'z'), (x,z+1,'z'))
                if (not axis or axis == along) and 0 <= u < X and 0 <= v < Z
                and owners[v, u] == b['number']]
        row = {'number': i, 'from': a['id'], 'to': b['id'], 'at': [x,y,z], 'axis': axis}
        if 'group' in item:
            row['group'] = _text(item['group'], 'group')
        report['interfaces'].append(row)
        if owners[z, x] != a['number'] or len(near) != 1:
            report['errors'].append(f'接口 {i} {row["at"]} 不在起区内，或沿轴未唯一邻接目标区')
            continue
        u, v, along = near[0]
        row.update(axis=along, neighbor=[u,y,v])
        if 'group' in row:
            line = (along, z if along == 'x' else x)
            if lines.setdefault(row['group'], line) != line:
                report['errors'].append(f'接口 {i} {row["at"]} 偏离共用轴线 {row["group"]}')


def layout(plan):
    """Return owners[z,x] (-1 outside, 0 unassigned, 1..n zone numbers) and a JSON report."""
    if not isinstance(plan, dict):
        raise ValueError('总图必须为 JSON 对象')
    X, Y, Z = _point(plan.get('size'), (16385, 4097, 16385), 'size')
    zones = plan.get('zones')
    if not X*Y*Z or X*Z > 16_777_216 or not isinstance(zones, list) or not 1 <= len(zones) <= 512:
        raise ValueError('尺寸须为正、平面至多 16777216 格、zones 需 1–512 个分区')
    ground = plan.get('ground_y', -1)
    if type(ground) is not int or not -1 <= ground < Y:
        raise ValueError('ground_y 越界')
    errors, warnings = [], []
    canonical = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)
    report = dict(schema=SCHEMA, size=[X,Y,Z], ground_y=ground, sha256=None,
                  plan_sha256=hashlib.sha256(canonical.encode()).hexdigest(),
                  zones=[], interfaces=[], errors=errors, warnings=warnings)
    owners = np.zeros((Z, X), np.int16)
    if 'boundary' in plan:
        owners[~_shape({'polygon': plan['boundary']}, (X,Z))] = -1
    protected = np.zeros_like(owners, bool)
    ids = set()
    for i, zone in enumerate(zones, 1):
        if not isinstance(zone, dict):
            raise ValueError('分区需为对象')
        key, name, kind = (_text(zone.get(k), k) for k in ('id', 'name', 'kind'))
        if key in ids or kind not in KINDS:
            raise ValueError(f'{key}: id 重复或 kind 未知')
        ids.add(key)
        locked = kind in PROTECTED
        cap = zone.get('max_y', ground if locked else None)
        if 'max_y' in zone and (type(cap) is not int or not (-1 if locked else 0) <= cap < Y):
            raise ValueError(f'{key}: max_y 越界')
        if kind == 'building' and cap is None:
            warnings.append(f'{key}: 未声明 max_y，不能核对限高')
        mask = _shape(zone, (X,Z))
        clipped = int((mask & (owners < 0)).sum())
        if clipped:
            warnings.append(f'{key}: 裁去地形外 {clipped} 格')
            mask &= owners >= 0
        conflict = mask & protected
        if conflict.any():
            z, x = np.unravel_index(conflict.argmax(), conflict.shape)
            errors.append(f'{key}: 试图覆盖已保护区域 {int(conflict.sum())} 格，首处 XZ=[{x},{z}]')
            mask &= ~protected
        overlap = int((mask & (owners > 0)).sum())
        owners[mask] = i
        if locked:
            protected |= mask
        report['zones'].append(dict(number=i, id=key, name=name, kind=kind, max_y=cap,
                                    overlap=overlap, clipped=clipped))
    counts = np.bincount((owners + 1).ravel(), minlength=len(zones)+2)
    report.update(outside=int(counts[0]), unassigned=int(counts[1]))
    if counts[1]:
        warnings.append(f'地形内 {counts[1]} 格未分配；刻意留白请标为 reserve')
    for row in report['zones']:
        row['area'] = int(counts[row['number']+1])
        if not row['area']:
            errors.append(f'{row["id"]}: 完全被覆盖或位于地形外')
    _interfaces(plan.get('interfaces', []), owners, report)
    report['ok'] = not errors
    return owners, report


def _compare(lite, owners, report):
    sha = quality.digest(lite)
    regions = read_litematic(lite)['regions']
    if len(regions) != 1:
        raise ValueError('请提供完整单区域主投影，不接受分片或多区域')
    region = next(iter(regions.values()))
    if region['position'] != (0,0,0) or list(region['size']) != report['size']:
        raise ValueError('主投影尺寸或原点不符，不能推测坐标偏移')
    if quality.digest(lite) != sha:
        raise ValueError('读取期间主投影内容发生变化')
    report['sha256'] = sha
    blocks, palette = region['blocks'], region['palette']
    solid = np.array([s.split('[')[0] not in ('minecraft:air', 'minecraft:cave_air', 'minecraft:void_air')
                      for s in palette])
    top = np.full(owners.shape, -1, dtype=np.int16)
    for y, layer in enumerate(blocks):
        top[solid[layer.T]] = y
    findings = report['violations'] = []
    outside = dict(number=-1, id='boundary', max_y=report['ground_y'])
    for zone in [outside, *report['zones']]:
        cap = zone['max_y']
        if cap is None:
            continue
        bad = (owners == zone['number']) & (top > cap)
        if bad.any():
            z, x = np.unravel_index(bad.argmax(), bad.shape)
            pos = [int(x), int(top[z,x]), int(z)]
            count = int(bad.sum())
            findings.append(dict(id=zone['id'], columns=count, at=pos, max_y=cap))
            report['errors'].append(f'{zone["id"]}: {count} 列越界或超过 Y={cap}，首处 {pos}')
    if report['unassigned']:
        n = int(((owners == 0) & (top > report['ground_y'])).sum())
        if n:
            report['warnings'].append(f'未分配区有 {n} 列高于基底，请确认用途')
    profiles = [audit._classify_state(s) for s in palette]
    for row in report['interfaces']:
        if 'neighbor' not in row:
            continue
        for x, y, z in (row['at'], row['neighbor']):
            base, foot, head = blocks[y-1:y+2, x, z]
            if profiles[base][1] <= 0 or not all(profiles[k][0] and palette[k].split('[')[0]
                    not in ('minecraft:water','minecraft:bubble_column') for k in (foot,head)):
                report['errors'].append(f'接口 {row["number"]} 缺地板或净空不足：{[x,y,z]}')
    report['ok'] = not report['errors']


def _font(size):
    for name in ('msyh.ttc', 'NotoSansCJK-Regular.ttc', 'DejaVuSans.ttf', 'Arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _draw(owners, report):
    X,Y,Z = report['size']
    zones = report['zones']
    img = Image.new('RGB', (1320, 1020 + 28*((len(zones)+2)//3)), '#f4f2eb')
    pen = ImageDraw.Draw(img)
    title, normal, small = (_font(n) for n in (24,17,14))
    ink, faded = '#193749', '#dadecf'
    cjk = Path(getattr(small, 'path', '')).name.lower() in ('msyh.ttc', 'notosanscjk-regular.ttc')
    heading = f'施工总图   /   X {X}   Y {Y}   Z {Z}      +X 向右    +Z 向下' if cjk else (
        f'SITE   /   X {X}   Y {Y}   Z {Z}      +X right    +Z down')
    n, empty = len(report['errors']), report['unassigned']
    status = f'{n} 项违规   /   {empty} 格未分配' if cjk else f'{n} errors   /   {empty} unassigned cells'
    pen.text((35,18), heading, ink, title)
    pen.text((908,23), status, ink, normal)
    legend = [*KINDS.values(), ('Unassigned','#cbc7bb'), ('Outside','#38495a')]
    cn = ('建筑','路桥','园林景观','自然','留白','禁建','天空','未分配','地形外')
    for j, (label, color) in enumerate(legend):
        left = 35+j*140
        pen.rectangle((left,66,left+15,81), color, ink)
        pen.text((left+22,63), cn[j] if cjk else label, ink, small)
    scale = min(600/X, 362/Z)
    w, h = max(1,round(X*scale)), max(1,round(Z*scale))
    pixels = np.asarray(Image.fromarray(owners.astype(np.int32)).resize((w,h), Image.Resampling.NEAREST))
    panels = (('01    用地总平面   /   分区编号', '02    最高标高 Y   /   深色较高，灰绿未设限',
               '03    路桥规划   /   接口编号', '04    园林、自然与保护范围') if cjk else
              ('01    Land use   /   zone numbers', '02    Max Y   /   dark = high, grey = unset',
               '03    Roads   /   interface numbers', '04    Garden, nature & protected space'))
    for j, caption in enumerate(panels):
        left, up = 30+(j%2)*644, 106+(j//2)*433
        pen.rounded_rectangle((left,up,left+616,up+420), 10, '#ffffff')
        pen.text((left+12,up+8), caption, ink, normal)
        ox, oz = left+308-w//2, up+228-h//2
        colors = ['#38495a', '#cbc7bb']
        for zone in zones:
            kind, cap = zone['kind'], zone['max_y']
            color = KINDS[kind][1]
            if j == 1:
                t = (cap+1)/Y if cap is not None else 0
                color = (int(203-167*t),int(231-151*t),int(245-116*t)) if cap is not None else faded
            elif (j == 2 and kind != 'road') or (j == 3 and kind in ('road','building')):
                color = faded
            colors.append(color)
        lut = np.array([ImageColor.getrgb(c) if isinstance(c,str) else c for c in colors], np.uint8)
        rgb = lut[pixels+1]
        if j == 0:
            edge = np.zeros_like(pixels, bool)
            edge[1:] |= pixels[1:] != pixels[:-1]
            edge[:,1:] |= pixels[:,1:] != pixels[:,:-1]
            rgb[edge] = rgb[edge] * .72
        img.paste(Image.fromarray(rgb), (ox,oz))
        pen.rectangle((ox-1,oz-1,ox+w,oz+h), outline=ink)
        if j == 0:
            # Anchor on a real zone pixel, including concave footprints. Skip tiny collisions.
            used = np.zeros_like(pixels, bool)
            for zone in sorted(zones, key=lambda r: r['area']):
                zs, xs = np.nonzero((pixels == zone['number']) & ~used)
                if not len(xs):
                    continue
                k = ((xs-xs.mean())**2 + (zs-zs.mean())**2).argmin()
                x,z = int(xs[k]), int(zs[k])
                used[max(0,z-19):z+20,max(0,x-28):x+29] = True
                pen.text((ox+x,oz+z), str(zone['number']), 'white', small, anchor='mm', stroke_width=2, stroke_fill=ink)
        marks = report.get('violations', []) if j == 1 else report['interfaces'] if j == 2 else []
        for row in marks:
            x,_,z = row['at']
            p = (ox+int((x+.5)*w/X), oz+int((z+.5)*h/Z))
            pen.text(p, str(row.get('number','!')), 'white', small, anchor='mm', stroke_width=3, stroke_fill='#b0383e')
    index = ('分区索引    /    名称    /    格数    /    最高标高 Y       |       ! 每区首处越界' if cjk else
             'INDEX     /     name    /    cells    /    Y cap       |       ! first breach per zone')
    pen.text((35,972), index, ink, normal)
    for i, row in enumerate(zones):
        x, y = 35+(i%3)*426, 1008+(i//3)*28
        pen.rectangle((x,y+3,x+14,y+17), KINDS[row['kind']][1], ink)
        cap = '-' if row['max_y'] is None else row['max_y']
        name = row['name'][:13] if cjk or row['name'].isascii() else row['id'].encode('ascii','replace').decode()[:13]
        pen.text((x+24,y), f'{i+1:02}   {name}   /   {row["area"]}   /   Y {cap}', ink, small)
    return img


def run(plan, out, lite=None, *, replace=False):
    """Write only site.png and site.json, replacing only a matching earlier pair."""
    out = Path(out).absolute()
    for part in (out, *out.parents):
        if part.is_symlink() or (part.exists() and getattr(part.lstat(), 'st_file_attributes', 0)
                                 & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError('输出目录不可经过链接或重解析点')
    image, data = out/'site.png', out/'site.json'
    for path in (image, data):
        if path.is_symlink() or (path.exists() and (not path.is_file() or not replace
                                     or (lite is not None and path.samefile(lite)))):
            raise ValueError(f'不能覆盖 {path.name}；请更换输出目录或用 --replace 重算旧总图')
    existing = image.exists() or data.exists()
    if existing:
        old = json.loads(data.read_text(encoding='utf-8'))
        if not isinstance(old, dict) or old.get('schema') != SCHEMA or old.get('image_sha256') != quality.digest(image):
            raise ValueError('旧文件不是匹配的总图报告和图片，拒绝替换')
    owners, report = layout(plan)
    if lite is not None:
        _compare(lite, owners, report)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        png, summary = Path(temp)/image.name, Path(temp)/data.name
        _draw(owners, report).save(png)
        report['image_sha256'] = quality.digest(png)
        summary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        for src, dst in ((png, image), (summary, data)):
            if existing:
                os.replace(src, dst)
            else:
                with dst.open('xb') as f:
                    f.write(src.read_bytes())
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--lite', type=Path)
    p.add_argument('--replace', action='store_true')
    args = p.parse_args(argv)
    try:
        if args.plan.resolve() in {(args.out/name).resolve() for name in ('site.json','site.png')}:
            raise ValueError('不能将输入计划用作输出')
        plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
        report = run(plan, args.out, args.lite, replace=args.replace)
    except (ValueError, OSError, EOFError, KeyError, TypeError) as exc:
        p.error(str(exc))
    print(json.dumps({key:report[key] for key in ('ok','unassigned','errors','warnings','sha256')}, ensure_ascii=False))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
