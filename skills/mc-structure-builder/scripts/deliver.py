"""Shared delivery pipeline. Only build() and a small plan are project-specific."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from mcgen import Grid, quality, render, validate_litematic
from mcgen.split import split_litematic
from review_gate import run_gate


def preview(g, plan, folder):
    folder.mkdir(parents=True, exist_ok=True)
    views = plan['views']
    if len(views) != 3 or len({tuple(v[0]) for v in views}) < 3:
        raise ValueError('登记三个不同视点：入口、主要室内/楼梯、整体')
    colors = plan.get('colors')
    images = render.render_all(g, str(folder), colors=colors, section_z=plan.get('section_z'))
    paths = list(map(Path, images.values()))
    for name, (eye, target) in zip(('入口','内部','整体'), views):
        path = folder / f'透视_{name}.png'
        render.render_perspective(g,path,eye=eye,target=target,colors=colors,width=480,height=300,
                                  max_dist=math.dist(eye,target)+max(g.X,g.Y,g.Z))
        paths.append(path)
    # One image for the model; full-size elevations/section remain available on disk.
    sheet = folder / '总览.png'
    render.contact_sheet([paths[6],paths[2],paths[4],paths[5]],sheet)
    return {p.name:quality.digest(p) for p in paths+[sheet]}


def _load_baseline(path, brief):
    """Treat a baseline as an artifact set, not an editable list of thresholds."""
    report = json.loads(path.read_text(encoding='utf8'))
    ref = quality.baseline_from(report)
    if ref['brief_id'] != brief:
        raise ValueError('基准题目或确认条件不同，未覆盖任何成品')
    # Only look beside the supplied report; its recorded absolute path may be stale.
    source = path.parent / Path(report['file'].replace('\\','/')).name
    if source.suffix != '.litematic' or not source.is_file() or quality.digest(source) != ref['source_sha256']:
        raise ValueError('基准主投影缺失或摘要不符；请将原投影与报告放在同一目录')
    plan = report['plan']
    fmt = validate_litematic(source, data_version=plan['data_version'], expected_size=plan['size'])
    actual = quality.replay(source,fmt,plan,plan['interior'])
    if not all(c['ok'] for c in actual) or quality.indicators(actual,plan) != ref['metrics']:
        raise ValueError('基准复算未通过，不能采用该报告的阈值')
    return ref, plan['views']


def deliver(g, plan, out, name, data_version, *, interior=True, split=False, draft=False, baseline=None,
            auto_split=None, extract=None):
    """Run the same workflow for custom designs and bundled sample projects."""
    if not isinstance(g, Grid) or type(data_version) is not int or data_version <= 0:
        raise ValueError('需要 Grid 和已核对的正整数 DataVersion')
    if not name.strip() or any(c in name for c in '\\/:*?"<>|'):
        raise ValueError('请使用不含路径分隔符的建筑名')
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    size = [g.X,g.Y,g.Z]
    plan = dict(plan, size=size, data_version=data_version, interior=interior)
    if 'baseline' in plan:
        raise ValueError('请用 --baseline 指定参考文件，不能直接写入比较阈值')
    plan['brief_id'] = quality.brief_id(plan.pop('brief'),size,data_version,interior)
    if baseline is not None:
        path = Path(baseline).resolve()
        if path.parent == out:
            raise ValueError('不能覆盖基准，请通过 --out 使用不同的目录')
        plan['baseline'], plan['views'] = _load_baseline(path,plan['brief_id'])
    if draft:
        preview(g,plan,out/'草稿')
        print('草稿，仅看图，不是验收：', out/'草稿'/'总览.png')
        return True
    if isinstance(plan.get('allowed_mask'),np.ndarray):
        plan['allowed_mask'] = plan['allowed_mask'].tolist()
    plan = json.loads(json.dumps(plan,allow_nan=False))
    lite = out / f'{name}_{g.X}x{g.Y}x{g.Z}.litematic'
    gate_path = out/'交付审查报告.json'
    quality.store(gate_path,dict(ok=False,failures=['生成或验收尚未完成']))
    meta = g.save(lite, name=name, data_version=data_version, description=plan['origin'])
    fmt = validate_litematic(lite, data_version=data_version,expected_size=size)
    quality.store(out/'格式校验报告.json',fmt)
    if not fmt['ok'] or fmt['sha256'] != meta['sha256']:
        raise ValueError(str(fmt['errors'][:2]) or '写入与读回不一致')
    quality.store(out/'构建统计.json',meta)
    # All geometry checks below operate on decoded bytes, never on the caller's pre-save grid.
    checks = quality.replay(lite,fmt,plan,interior)
    reviews = [('A1','格式校验',True),('E5',plan.get('revision',''),bool(plan.get('revision','').strip())),
               ('E6',plan['origin'],bool(plan['origin'].strip()))]
    checks.extend(dict(id=i,name=i,detail=note,ok=ok) for i,note,ok in reviews)
    hashes = preview(g,plan,out/'预览')
    checks.append(dict(id='E3',name='预览生成',ok=True,detail='离线图已生成；人工观感需另行看图'))
    failures = [c for c in checks if not c['ok']]
    report = dict(title=name+' 结构审计',file=str(lite),sha256=fmt['sha256'],schema='mcgen/2',
                  plan=plan,previews=hashes,checks=checks,ok=not failures,total=len(checks),
                  passed=len(checks)-len(failures))
    quality.store(out/'审计报告.json',report)
    print('预览：',out/'预览'/'总览.png')
    if failures:
        for c in failures[:4]:
            reason = c['data'].get('missing_colors') if c['id']=='E8' else None
            print('FAIL',c['id'],c['name'],str(reason or c['detail'])[:190])
        quality.store(gate_path,dict(ok=False,failures=[c['id'] for c in failures],sha256=fmt['sha256']))
        print('未通过，先修上述问题。详情：',out/'审计报告.json')
        return False
    gate = run_gate(lite,data_version=data_version,expected_size=size,no_interior=not interior,quiet=True)
    if not gate['ok']:
        print('FAIL',str(gate['failures'][:2])[:400]); return False
    by_id = {c['id']:c.get('data',{}) for c in checks}
    density = by_id['E10']
    print(f"REVIEW GATE PASS | {len(checks)} 项 | {density['building_count']} 栋 | 占地 {density['built_ratio']:.1%}",
          '可达 '+str(by_id['C6']['reached_targets']) if interior else '无内饰')
    if 'REF' in by_id:
        print('同题基准通过：',by_id['REF']['reference']['source_sha256'][:12])
    print('完整版：',lite)
    if auto_split is None or extract is None:
        from studio import Studio
        settings = Studio().settings
        if auto_split is None: auto_split = settings['split']
        if extract is None: extract = settings['extract']
    if split or (auto_split and (max(size)>512 or meta['total_blocks']>1500000)):
        result = split_litematic(lite,out/'分区',name=name)
        print('分区：',result['total_tiles'],result['guide_path'])
    if extract:
        from studio_extract import collect
        try:
            if g.blocks.size > 64000000 and not plan.get('candidates'):
                print('大项目请登记候选范围，跳过全图自动识别。')
            else:
                result = collect(lite,plan,out,auto=g.blocks.size <= 64000000)
                if result['count']: print('本地候选（未入库）：',result['count'],result['path'])
                if result['skipped']: print('跳过候选：',len(result['skipped']),result['skipped'][0])
        except (ValueError, OSError, RuntimeError) as err:
            print('候选提炼未完成：',str(err)[:200])
    return True


def main(build, name, version, output, *, interior=True, argv=None):
    ap = argparse.ArgumentParser(description='只输出关键结果，完整证据写入项目目录')
    ap.add_argument('--draft',action='store_true')
    tiles = ap.add_mutually_exclusive_group()
    tiles.add_argument('--split',action='store_true')
    tiles.add_argument('--no-split',action='store_true')
    ap.add_argument('--extract',action=argparse.BooleanOptionalAction,default=None)
    ap.add_argument('--baseline',type=Path,help='同题且已认可的新版审计报告，不会改写基准')
    ap.add_argument('--out',default=output)
    args = ap.parse_args(argv)
    grid, plan = build()
    ok = deliver(grid,plan,args.out,name,version,interior=interior,split=args.split,draft=args.draft,baseline=args.baseline,
                 auto_split=False if args.no_split else None,extract=args.extract)
    return 0 if ok else 1


if __name__ == '__main__':
    from mcgen.atelier import academy
    sys.exit(main(academy,'子午星院',4189,'学院样板'))
