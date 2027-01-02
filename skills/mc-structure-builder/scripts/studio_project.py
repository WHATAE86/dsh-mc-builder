"""Connect the approved site, the actual projection and fixed-camera review evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import studio_site
import studio_team as team
import studio_tour
import studio_zones


def collect(folder, *, delivery=None, stops=None):
    out = Path(folder).resolve()
    path = out/'总体规划.json'
    tasks = out/'任务清单.json'
    plan = team._load(tasks) if tasks.is_file() else None
    if plan:
        problems=studio_zones.validate(out,plan)
        if problems: raise ValueError('；'.join(problems[:3]))
    if path.is_symlink() or path.exists() and path.stat().st_size>4*1024*1024:
        raise ValueError('总体规划须为项目内的普通 JSON 文件，最多 4 MiB')
    if not path.exists() and delivery is None:
        raise ValueError('请先按项目约束编写总体规划.json')
    lite=None
    if delivery is not None:
        if plan and plan['settings']['subagents'] and team.roster(out,plan)['status']!='confirmed':
            raise ValueError('分工或总体规划尚未确认')
        files=list(Path(delivery).glob('*.litematic'))
        if len(files)!=1: raise ValueError('成品目录须有唯一完整主投影')
        lite=files[0]
    result=dict(ok=True,images=[],issues=[],notes=[])
    if path.is_file():
        site=studio_site.run(team._load(path), out/'总图',lite,replace=True)
        result['images'].append('总图/site.png')
        result['issues'].extend(site['errors'])
        result['notes'].extend(site['warnings'])
        result['ok'] &= site['ok']
    if lite is not None:
        history=out/'验收'/'版本'
        previous=max((p for p in history.glob('*') if p.name.isdigit() and p.is_dir()),default=None)
        tour=studio_tour.tour(delivery,out/'巡检',stops=stops,
                              previous=previous/'巡检' if previous else None,replace=True)
        if path.is_file() and site['sha256']!=tour['sha256']:
            raise ValueError('总图与巡检期间投影已改动，请重新核验')
        result.update(stops=len(tour['stops']),sha256=tour['sha256'])
        result['images'].append('巡检/巡检.png')
        result['issues'].extend(s['name']+' 站位无效或不可达' for s in tour['stops'] if not s['ok'])
        result['notes'].extend(tour['suggestions'])
        result['ok'] &= tour['ok']
    result['issues']=result['issues'][:6]
    result['notes']=result['notes'][:6]
    result['next']='先看图并核对需求，不代表五项验收通过' if lite else '核对总图和留白，不会启动智能体'
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--delivery',type=Path)
    p.add_argument('--stops',type=Path)
    args=p.parse_args()
    try:
        if args.stops and not args.delivery: p.error('--stops 只用于成品巡检')
        report=collect(args.out,delivery=args.delivery,stops=args.stops)
    except (OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        p.error(str(exc)[:360])
    print(json.dumps(report,ensure_ascii=False))
    return 0 if report['ok'] else 1


if __name__=='__main__':sys.exit(main())
