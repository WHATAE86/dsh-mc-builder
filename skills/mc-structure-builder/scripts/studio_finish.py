#!/usr/bin/env python3
"""主管先 --prepare 取证据指纹，看图复核后 --review F.json。脚本不替人打分或派工。"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import review_gate
import studio_site
import studio_team
import studio_tour
from mcgen.quality import digest, store

CHECKS = ('工程', '结构', '需求', '艺术', '玩家')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    require(isinstance(data, dict), f'{path.name} 应为对象')
    return data


def fingerprint(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def cameras(tour):
    return [[s[k] for k in ('name', 'feet', 'eye', 'target')] for s in tour['stops']]


def evidence(out, delivery, team, versions):
    """收集原件，不把缓存中的通过标记当作结论。缺证、串版均须先补齐。"""
    dirs = sorted(p for p in versions.glob('*') if p.name.isdigit())
    require(all(p.name == f'{i:04d}' for i, p in enumerate(dirs, 1)), '验收历史不连续')
    history = [load(p / '验收.json') for p in dirs]
    prev = history[-1] if history else {}
    latest = versions.parent / '验收.json'
    if latest.exists():
        require(prev and prev == load(latest), '最新验收与版本档案不符，请先核对历史')
    require(prev.get('verdict') != 'pause', '返工已达上限，等待用户决定')
    lites = list(delivery.glob('*.litematic'))
    require(len(lites) == 1, '成品目录须有唯一主投影')
    lite = lites[0]
    sha = digest(lite)
    require(all(h['sha256'] != sha for h in history), '此投影已经归档，请提交新版本')
    files = {'成品/' + lite.name: lite}

    def read(key, path):
        files[key] = path
        return load(path)

    audit = read('成品/审计报告.json', delivery / '审计报告.json')
    gate = read('成品/交付审查报告.json', delivery / '交付审查报告.json')
    require(audit.get('schema') == 'mcgen/2' and gate.get('sha256') == audit.get('sha256') == sha,
            '闸门、审计与主投影不一致')
    plan = audit['plan']
    for name in audit['previews']:
        require(Path(name).name == name and name.endswith('.png'), '非法预览路径')
        files['成品/预览/' + name] = delivery / '预览' / name

    failures = []
    files['巡检/巡检.json'] = out / '巡检/巡检.json'
    files['巡检/巡检.png'] = out / '巡检/巡检.png'
    tour = studio_tour._previous(out / '巡检')[0]  # 同时核对图内的机位和报告戳
    require(tour['sha256'] == sha and tour['size'] == plan['size']
            and tour['audit_sha256'] == digest(files['成品/审计报告.json'])
            and 1 <= len(cameras(tour)) <= 8, '巡检证据与成品不符')
    if tour.get('ok') is not True or not all(s.get('ok') is True for s in tour['stops']):
        failures.append('玩家巡检未通过')
    if prev:
        old = dirs[-1] / '巡检'
        before = studio_tour._previous(old)[0]
        link = tour.get('previous') or {}
        require(link.get('sha256') == before['sha256'] == prev['sha256']
                and link.get('image_sha256') == before['image_sha256']
                and cameras(tour) == cameras(before), f'请按上一版同机位对比：--previous {old} --replace')

    projects = {p for p in (out, delivery.parent) if any((p / f).exists() for f in ('任务清单.json', '分工确认.json'))}
    if team:
        projects.add(Path(team).resolve())
    require(len(projects) <= 1, '项目任务清单有歧义')
    project = next(iter(projects), None)
    site_plan = out / '总体规划.json'
    if project and (project / site_plan.name).exists():
        if site_plan.exists():
            require(load(site_plan) == load(project / site_plan.name), '项目与验收使用了不同的总体规划')
        site_plan = project / site_plan.name
    site_required = site_plan.exists() or (out / '总图').exists() or prev.get('site', False)
    if site_required:
        site = read('总图/site.json', out / '总图/site.json')
        files['总图/site.png'] = out / '总图/site.png'
        require(site['schema'] == studio_site.SCHEMA and site['sha256'] == sha and site['size'] == plan['size']
                and site['image_sha256'] == digest(files['总图/site.png']), '总图与成品不符')
        if site_plan.exists() or (dirs and (dirs[-1] / '总体规划.json').exists()):
            require(site['plan_sha256'] == fingerprint(read('总体规划.json', site_plan)), '总体规划已变化')
        if site.get('ok') is not True or site['errors'] or site['violations'] or not site['zones']:
            failures.append('总平面复核未通过')

    independent = False
    limit = prev.get('max_retries', 3)
    if project:
        task = read('团队/任务清单.json', project / '任务清单.json')
        cfg = task['settings']
        require(task['schema'] == studio_team.SCHEMA_PLAN and not task.get('simulated_roles')
                and task['size'] == plan['size'] and task['data_version'] == plan['data_version'],
                '团队计划与成品不符或仅是模拟演示')
        limit = min(limit, cfg['retries'])
        independent = cfg['independent_review'] is True
        require(independent == bool(studio_team._members(task, 'reviewer')), '独立复核席位与设置不一致')
        if cfg['subagents']:
            require(delivery == (project / '成品').resolve(), '团队只能验收本项目成品')
            require(studio_team.roster(project, task)['status'] == 'confirmed', '团队分工尚未确认或已变化')
            files['团队/分工确认.json'] = project / '分工确认.json'
            for member in studio_team._members(task, 'reviewer'):
                name = studio_team._safe_rel(member['opinion_file'])
                opinion = read('团队/' + name, project / name)
                require(not opinion.get('simulated'), '模拟意见不能充当独立评审')
            for name in ('融合方案.json', '方案对比.png', '约束检查.json', '方案对比.json'):
                files['团队/' + name] = project / name
            progress = project / '派发进度.json'
            if progress.is_file():
                files['团队/派发进度.json'] = progress
            source = delivery / '融合来源.json'
            if source.exists():
                origin = read('成品/融合来源.json', source)
                require(origin['litematic_sha256'] == sha and origin['fusion_sha256'] == digest(project / '融合方案.json'),
                        '成品与团队融合来源不一致')
        else:
            require(not independent and not (project / '分工确认.json').exists(), '单人项目不能沿用多人分工或独立评审')
            project = None
    require(project or not (prev.get('team') or (delivery / '融合来源.json').exists()), '缺少原团队项目')
    require(independent or not prev.get('independent_review'), '不能绕过原独立评审')
    hashes = {key: digest(path) for key, path in files.items()}
    require(hashes['成品/' + lite.name] == sha, '取证期间投影已变化')
    version = len(history) + 1
    info = dict(version=version, sha256=sha, evidence=fingerprint([str(out), version, hashes]),
                site=site_required, team=bool(project), independent_review=independent,
                mode='团队独立复核' if independent else '主管或真人复核（非独立）',
                retries_used=sum(h['verdict'] == 'rework' for h in history), max_retries=limit, failures=failures)
    return info, files, hashes, lite, plan, project


def inspect_review(record, info, size):
    def text(s):
        return isinstance(s, str) and s.strip()

    require(all(record.get(k) == info[k] for k in ('sha256', 'evidence')), '复核记录过期或未绑定本轮证据')
    require(text(record.get('reviewer')) and not record.get('simulated'), '缺少真实复核署名')
    for field in CHECKS:
        check = record['checks'].get(field, {})
        require(type(check.get('ok')) is bool and text(check.get('detail')), f'缺少{field}复核结论或依据')
        if not check['ok']:
            info['failures'].append(field + '：' + check['detail'])
    issues = record.get('issues', [])
    require(isinstance(issues, list), '返工清单应为数组')
    for item in issues:
        at = item.get('at')
        require(isinstance(at, list) and len(at) == 3 and all(type(x) is int and 0 <= x < n
                for x, n in zip(at, size)) and text(item.get('owner')) and text(item.get('reason')),
                '每处返工须有范围内的 [x,y,z]、负责人及理由')
    return issues


def finish(out, delivery, review=None, *, team=None, retries=3):
    out, delivery = Path(out).resolve(), Path(delivery).resolve()
    root = out / '验收'
    versions = root / '版本'
    try:
        require(type(retries) is int and 0 <= retries <= 3, '返工上限应在 0..3')
        info, files, hashes, lite, plan, project = evidence(out, delivery, team, versions)
        if review is None:
            return dict(info, verdict='prepare', ok=False)
        record = load(Path(review))
        issues = inspect_review(record, info, plan['size'])
        versions.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as temp:
            stage = Path(temp) / '存档'
            stage.mkdir()
            if '总体规划.json' in files:
                site = studio_site.run(load(files['总体规划.json']), Path(temp) / '复算总图', lite)
                require(site == load(files['总图/site.json']), '总平面复算结果不一致')
            gate = review_gate.run_gate(lite, data_version=plan['data_version'], expected_size=plan['size'],
                                        no_interior=plan['interior'] is False, quiet=True, out=stage / '门禁复算.json')
            if gate['ok'] is not True or gate.get('sha256') != info['sha256']:
                info['failures'].extend(gate['failures'] or ['门禁复算未通过'])
            else:
                require(load(files['成品/交付审查报告.json']) == load(stage / '门禁复算.json'),
                        '原交付审查报告与复算不同，请重新生成并复核')
            if project:
                panel = studio_team.review(project, gate_report=gate)
                store(stage / '团队复核.json', panel)
                if panel['verdict'] != 'pass':
                    info['failures'].extend(panel['issues'] or ['团队未通过'])
                info['retries_used'] += panel['retries_used']
            require(not info['failures'] or issues, '；'.join(info['failures']) + '；请主管补充局部返工清单')
            info['max_retries'] = min(info['max_retries'], retries)
            verdict = 'pass'
            if issues:
                verdict = 'rework' if info['retries_used'] < info['max_retries'] else 'pause'
                if verdict == 'rework':
                    info['retries_used'] += 1
                else:
                    info['failures'].append('返工已达上限，等待用户决定')
                store(stage / '局部返工.json', dict(verdict=verdict, issues=issues, sha256=info['sha256']))
            info.update(ok=verdict == 'pass', verdict=verdict, issues=issues,
                        reviewer=record['reviewer'], checks=record['checks'])
            for key, source in files.items():
                target = stage / key
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                require(digest(target) == hashes[key], f'复核期间证据变化：{key}')
            store(stage / '复核.json', record)
            store(stage / '验收.json', info)
            stage.rename(versions / f"{info['version']:04d}")
            latest = Path(temp) / '验收.json'
            store(latest, info)
            latest.replace(root / latest.name)
            if project:
                import studio_clock
                studio_clock.finish(project,info)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError) as exc:
        return dict(ok=False, verdict='pause', failures=[str(exc)], issues=[])
    return info


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('out', 'delivery', 'team'):
        parser.add_argument('--' + key, required=key != 'team')
    parser.add_argument('--retries', type=int, default=3)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--prepare', action='store_true')
    action.add_argument('--review')
    args = vars(parser.parse_args(argv))
    args.pop('prepare')
    result = finish(**args)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['verdict'] in ('prepare', 'pass') else 1


if __name__ == '__main__':
    raise SystemExit(main())
