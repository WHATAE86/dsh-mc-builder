"""Post-delivery extraction of original candidate components (pure data only).

Reads an accepted final .litematic plus its audit report, turns registered
``plan['candidates']`` (or conservatively auto-detected isolated parts) into an
importable candidate library ZIP, and never uploads anything or executes code
from a model/repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from mcgen import Grid, components, quality, validate_litematic
from mcgen.grid import canonical_state, parse_state

CANDIDATE_ZIP = '候选构件.zip'
AUDIT_NAME = '审计报告.json'
GATE_NAME = '交付审查报告.json'
LIBRARY_ID = 'studio.candidates'
LIBRARY_NAME = '项目候选构件'
MAX_AUTO = 8
MAX_PREVIEW_BYTES = 512 * 1024


def _canonical(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _path(value) -> Path:
    if isinstance(value, Path):
        return value
    if isinstance(value, str):
        return Path(value)
    raise ValueError('path must be str or Path')


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'无法读取审核报告: {path.name}: {exc}') from exc
    if not isinstance(data, dict):
        raise ValueError(f'审核报告格式错误: {path.name}')
    return data


def _verified(lite: Path, plan: dict, out: Path) -> str:
    """Require the accepted main projection, matching SHA256 and passed audit."""
    if not lite.is_file() or lite.suffix != '.litematic':
        raise ValueError('缺少最终主投影 .litematic')
    sha = quality.digest(lite)
    audit_path = next((p for p in (out / AUDIT_NAME, lite.parent / AUDIT_NAME) if p.is_file()), None)
    if audit_path is None:
        raise ValueError('缺少审计报告，不能提炼候选')
    report = _read_json(audit_path)
    if report.get('ok') is not True:
        raise ValueError('审计报告未通过，不能提炼候选')
    if report.get('sha256') != sha:
        raise ValueError('审计报告 SHA256 与主投影不一致')
    recorded = str(report.get('file', '')).replace('\\', '/').rsplit('/', 1)[-1]
    if recorded and recorded != lite.name:
        raise ValueError('审计报告对应的主投影不是当前文件')
    checks = report.get('checks')
    if not isinstance(checks, list) or not checks or any(c.get('ok') is not True for c in checks):
        raise ValueError('审计报告含未通过检查项')
    gate_path = next((p for p in (out / GATE_NAME, lite.parent / GATE_NAME) if p.is_file()), None)
    if gate_path is not None:
        gate = _read_json(gate_path)
        if gate.get('ok') is not True:
            raise ValueError('交付审查未通过，不能提炼候选')
        if gate.get('sha256') and gate['sha256'] != sha:
            raise ValueError('交付审查报告 SHA256 与主投影不一致')
    fmt = validate_litematic(str(lite), data_version=plan.get('data_version'), expected_size=plan.get('size'))
    if not fmt.get('ok') or fmt.get('sha256') != sha or quality.digest(lite) != sha:
        raise ValueError('主投影格式校验或复核摘要不一致')
    return sha


def _bounds(box, g: Grid):
    if (not isinstance(box, (tuple, list)) or len(box) != 6
            or any(isinstance(v, bool) or not isinstance(v, int) for v in box)):
        raise ValueError('box 必须是 6 个整数 [x0,x1,y0,y1,z0,z1]')
    lo_x, hi_x = sorted((box[0], box[1]))
    lo_y, hi_y = sorted((box[2], box[3]))
    lo_z, hi_z = sorted((box[4], box[5]))
    if not (0 <= lo_x <= hi_x < g.X and 0 <= lo_y <= hi_y < g.Y and 0 <= lo_z <= hi_z < g.Z):
        raise ValueError('box 超出主投影范围')
    return lo_x, hi_x, lo_y, hi_y, lo_z, hi_z


def _occupied_bbox(g: Grid, b):
    lo_x, hi_x, lo_y, hi_y, lo_z, hi_z = b
    for y in range(lo_y, hi_y + 1):
        for x in range(lo_x, hi_x + 1):
            for z in range(lo_z, hi_z + 1):
                if g.blocks[y, x, z] != 0:
                    return (x, x, y, y, z, z)
    return None


def _tight_bbox(g: Grid, b):
    lo_x, hi_x, lo_y, hi_y, lo_z, hi_z = b
    xs, ys, zs = [], [], []
    for y in range(lo_y, hi_y + 1):
        for x in range(lo_x, hi_x + 1):
            for z in range(lo_z, hi_z + 1):
                if g.blocks[y, x, z] != 0:
                    xs.append(x); ys.append(y); zs.append(z)
    if not xs:
        return None
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def _recipe_matches(g: Grid, bounds, recipe: dict, meta: dict) -> bool:
    """Instantiate the recipe and require an exact voxel match with the region."""
    if not isinstance(recipe, dict) or set(recipe) != {'kind', 'params'}:
        return False
    bb = _tight_bbox(g, bounds)
    if bb is None:
        return False
    probe = dict(meta, recipe=recipe)
    try:
        built = components.build(probe)  # validates recipe & params; never executes code
    except (ValueError, TypeError, KeyError):
        return False
    size = (bb[1] - bb[0] + 1, bb[3] - bb[2] + 1, bb[5] - bb[4] + 1)
    if (built.X, built.Y, built.Z) != size:
        return False
    for ly in range(built.Y):
        for lx in range(built.X):
            for lz in range(built.Z):
                want = canonical_state(built.get(lx, ly, lz))
                have = canonical_state(g.get(bb[0] + lx, bb[2] + ly, bb[4] + lz))
                if want != have:
                    return False
    return True


def _make_candidate(spec: dict, g: Grid, data_version: int) -> dict:
    bounds = _bounds(spec['box'], g)
    if any(bounds[n+1] - bounds[n] >= components.MAX_DIM for n in (0, 2, 4)):
        raise ValueError('候选范围过大')
    cid = spec['id']
    name = spec['name']
    category = spec['category']
    if 'recipe' in spec and spec['recipe'] is not None:
        meta = {
            'id': cid, 'name': name, 'version': '1.0.0', 'category': category,
            'tags': list(spec.get('tags') or ()),
            'description': spec.get('description') or '项目成品提炼的纯数据候选构件。',
            'status': 'candidate',
            'minDataVersion': data_version, 'maxDataVersion': data_version,
        }
        if not _recipe_matches(g, bounds, spec['recipe'], meta):
            raise ValueError('配方实例化与原区域不一致')
        data = dict(meta, recipe=spec['recipe'])
        components.validate(data)
        return data
    return components.extract(
        g, spec['box'], id=cid, name=name, category=category,
        data_version=data_version, tags=spec.get('tags') or (),
    )


def _isolated(g: Grid, box, allowed: set) -> bool:
    """Require a clean one-cell halo so no neighbouring wall/railing leaks in."""
    lo_x, hi_x, lo_y, hi_y, lo_z, hi_z = box
    for y in range(max(0, lo_y - 1), min(g.Y, hi_y + 2)):
        for x in range(max(0, lo_x - 1), min(g.X, hi_x + 2)):
            for z in range(max(0, lo_z - 1), min(g.Z, hi_z + 2)):
                if g.blocks[y, x, z] == 0:
                    continue
                if y == lo_y - 1:
                    continue  # supporting floor layer under the part is not included
                if (lo_x <= x <= hi_x and lo_y <= y <= hi_y and lo_z <= z <= hi_z
                        and (x, y, z) in allowed):
                    continue
                return False
    return True


def _base_name(state: str) -> str:
    return parse_state(state)[0].split(':')[-1]


def _auto_candidates(g: Grid, data_version: int, used_ids: set) -> list[dict]:
    """Conservatively detect isolated stair flights and lamp posts."""
    spec_by_id = {}
    palette_bases = [_base_name(s) for s in g.palette]
    occ = (g.blocks != 0)
    stair_ids = {i for i, b in enumerate(palette_bases) if b.endswith('_stairs')}
    light_ids = {i for i, b in enumerate(palette_bases) if b in components.LIGHT}
    stem_ids = {i for i, b in enumerate(palette_bases)
                if b.endswith(('_fence', '_bars', '_chain', '_posts'))
                or b in {'chain', 'stone_bricks', 'polished_andesite', 'iron_block'}}

    # Straight stair flights of one state with a regular height progression.
    if stair_ids:
        ys, xs, zs = np.nonzero(np.isin(g.blocks, list(stair_ids)))
        visited = set()
        for y, x, z in zip(ys.tolist(), xs.tolist(), zs.tolist()):
            state = int(g.blocks[y, x, z])
            if (x, y, z) in visited:
                continue
            stack = [(x, y, z)]
            group = set()
            while stack:
                cx, cy, cz = stack.pop()
                if (cx, cy, cz) in visited or int(g.blocks[cy, cx, cz]) != state:
                    continue
                visited.add((cx, cy, cz))
                group.add((cx, cy, cz))
                # Stair treads step diagonally (one up, one forward), so group
                # across 26-neighbourhood and validate the run shape below.
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            if dx == dy == dz == 0:
                                continue
                            nx, ny, nz = cx + dx, cy + dy, cz + dz
                            if (0 <= nx < g.X and 0 <= ny < g.Y and 0 <= nz < g.Z
                                    and int(g.blocks[ny, nx, nz]) == state and (nx, ny, nz) not in visited):
                                stack.append((nx, ny, nz))
            if not 2 <= len(group) <= components.MAX_SNAPSHOT_BLOCKS:
                continue
            gx = {p[0] for p in group}; gy = {p[1] for p in group}; gz = {p[2] for p in group}
            if len(gx) != 1 and len(gz) != 1:
                continue
            if len(gy) < 2:
                continue
            axis = 'x' if len(gx) > 1 else 'z'
            coords = sorted(gx if axis == 'x' else gz)
            if coords[-1] - coords[0] + 1 != len(coords) or len(coords) != len(group):
                continue
            levels = [(min(y for ax, y, zz in group if (ax if axis == 'x' else zz) == c)) for c in coords]
            steps = [levels[i + 1] - levels[i] for i in range(len(levels) - 1)]
            if any(s not in (1, 2) for s in steps) or len(set(steps)) > 1:
                continue
            box = (min(gx), max(gx), min(gy), max(gy), min(gz), max(gz))
            if not _isolated(g, box, group):
                continue
            cid = f'stairs.auto.{len(spec_by_id) + 1}'
            while cid in used_ids or cid in spec_by_id:
                cid = f'stairs.auto.{int(cid.rsplit(".", 1)[-1]) + 1}'
            spec_by_id[cid] = {'id': cid, 'name': '自动提炼楼梯段', 'category': 'stairs',
                               'box': list(box), 'tags': ['自动提炼']}

    # Isolated single-column lamp posts: a light block on a short fence/bars stem.
    if light_ids and stem_ids:
        ly, lx, lz = np.nonzero(np.isin(g.blocks, list(light_ids)))
        for y, x, z in zip(ly.tolist(), lx.tolist(), lz.tolist()):
            if len(spec_by_id) >= MAX_AUTO:
                break
            stem = []
            cy = y - 1
            while cy >= 1 and int(g.blocks[cy, x, z]) in stem_ids and len(stem) < 8:
                stem.append((x, cy, z))
                cy -= 1
            if not stem or cy < 0 or g.blocks[cy, x, z] == 0:
                continue  # no solid ground support below
            allowed = {(x, y, z), *stem}
            box = (x, x, cy + 1, y, z, z)
            if not _isolated(g, box, allowed):
                continue
            cid = f'lighting.auto.{len(spec_by_id) + 1}'
            while cid in used_ids or cid in spec_by_id:
                cid = f'lighting.auto.{int(cid.rsplit(".", 1)[-1]) + 1}'
            spec_by_id[cid] = {'id': cid, 'name': '自动提炼灯柱', 'category': 'lighting',
                               'box': list(box), 'tags': ['自动提炼']}
            if len(spec_by_id) >= MAX_AUTO:
                break
    return list(spec_by_id.values())[:MAX_AUTO]


def _existing_shas(out: Path) -> set[str]:
    root = out / '候选库'
    path = root / 'catalog.json'
    if not root.is_dir() or not path.is_file():
        return set()
    try:
        index = json.loads(path.read_text(encoding='utf-8'))
        return {e['sha256'] for e in index.get('items', []) if isinstance(e, dict) and 'sha256' in e}
    except (OSError, ValueError, TypeError):
        return set()


def _write_pack(out: Path, entries: list[tuple[dict, bytes, bytes | None]]) -> Path:
    target = out / CANDIDATE_ZIP
    suffix = 1
    while target.exists():
        suffix += 1
        target = out / f'候选构件_{suffix}.zip'
    out.mkdir(parents=True, exist_ok=True)
    files = {
        'library.json': _canonical({'schema': 1, 'id': LIBRARY_ID, 'name': LIBRARY_NAME, 'version': '1.0.0'}),
        'catalog.json': _canonical({
            'schema': 1,
            'items': [{'id': data['id'], 'sha256': hashlib.sha256(raw).hexdigest()} for data, raw, _ in entries],
        }),
    }
    for data, raw, png in entries:
        files[f'components/{data["id"]}.json'] = raw
        if png:
            files[f'previews/{data["id"]}.png'] = png
    fd, tmp = tempfile.mkstemp(prefix='.candidate-', suffix='.zip', dir=str(out))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in sorted(files):
                zf.writestr(rel, files[rel])
        os.chmod(tmp, 0o644)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return target


def collect(lite, plan, out, *, only=None, auto: bool = False) -> dict:
    """Export accepted, deduplicated candidate components into ``out/候选构件.zip``."""
    lite, out = _path(lite), _path(out)
    if not isinstance(plan, dict):
        raise ValueError('plan 必须是 dict')
    _verified(lite, plan, out)
    g = Grid.from_litematic(str(lite))
    data_version = plan.get('data_version')
    if isinstance(data_version, bool) or not isinstance(data_version, int) or not (1 <= data_version <= 99999):
        raise ValueError('plan 缺少有效 data_version')

    registered = plan.get('candidates') or []
    if not isinstance(registered, list):
        raise ValueError('plan.candidates 必须是列表')
    specs = [s for s in registered if isinstance(s, dict)]
    if only is not None:
        wanted = {str(i) for i in (only if isinstance(only, (list, tuple, set)) else [only])}
        specs = [s for s in specs if s.get('id') in wanted]
    elif not specs or auto:
        existing_ids = {s.get('id') for s in registered if isinstance(s, dict)}
        auto_specs = _auto_candidates(g, data_version, existing_ids)
        specs = (specs + auto_specs) if auto else auto_specs

    known_shas = _existing_shas(out)
    seen_recipes: set[str] = set()
    accepted_ids = set()
    entries: list[tuple[dict, bytes, bytes | None]] = []
    items: list[dict] = []
    skipped: list[dict] = []

    for spec in specs:
        cid = spec.get('id')
        try:
            if not isinstance(cid, str) or not components.ID_RE.fullmatch(cid) or '..' in cid:
                raise ValueError('id 非法')
            data = _make_candidate(spec, g, data_version)
            raw = components.dumps(data)
            sha = hashlib.sha256(raw).hexdigest()
            recipe_key = hashlib.sha256(_canonical(data['recipe'])).hexdigest()
            if cid in accepted_ids or sha in known_shas or recipe_key in seen_recipes:
                skipped.append({'id': cid, 'reason': 'duplicate_candidate'})
                continue
            known_shas.add(sha)
            accepted_ids.add(cid)
            seen_recipes.add(recipe_key)
            png = None
            try:
                candidate_png = components.preview(data)
                if len(candidate_png) <= MAX_PREVIEW_BYTES:
                    png = candidate_png
            except (ValueError, OSError, RuntimeError):
                pass
            entries.append((data, raw, png))
            items.append({
                'id': cid, 'name': data['name'], 'category': data['category'],
                'status': 'candidate', 'sha256': sha,
                'recipe_kind': data['recipe']['kind'],
            })
        except (ValueError, TypeError, KeyError) as exc:
            skipped.append({'id': cid if isinstance(cid, str) else None, 'reason': str(exc)[:160]})

    path = _write_pack(out, entries) if entries else None
    return {'count': len(entries), 'path': str(path) if path else None, 'items': items, 'skipped': skipped}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='从已验收成品提炼原创候选构件包（纯本地、无代码执行）')
    ap.add_argument('--lite', required=True, type=Path, help='已验收最终主投影 .litematic')
    ap.add_argument('--plan', required=True, type=Path, help='交付计划 JSON')
    ap.add_argument('--out', required=True, type=Path, help='交付目录（含审计报告）与 ZIP 输出目录')
    ap.add_argument('--id', action='append', dest='ids', help='仅导出指定候选 id，可重复')
    ap.add_argument('--auto', action='store_true', help='除登记候选外也自动提取孤立部件')
    args = ap.parse_args(argv)
    plan = json.loads(args.plan.read_text(encoding='utf-8'))
    result = collect(args.lite, plan, args.out, only=args.ids, auto=args.auto)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main())
