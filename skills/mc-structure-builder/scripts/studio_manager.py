#!/usr/bin/env python3
"""主管策略 CLI：项目级提案校验与执行期安全调整。

只做本地确定性校验与记录；绝不调用模型、绝不读取令牌、绝不提交或改动用户设置。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import studio as S
import studio_team as T
import studio_routes as routes
from studio_budget import (ROLE_KEYS, LEAD_ESTIMATE, MAX_PROJECT,
                           normalize_team, automatic_team, validate_allocation)
from studio_policy import DEFAULT_MANAGEMENT, PHASES, normalize_management, management_summary

FUSION_PHASES = PHASES
EXTRA_PHASES = ('prepare', 'build', 'review')
JOB_STAGE = {job: spec['stage'] for job, spec in T.JOB_SPECS.items()}

PROPOSAL_KEYS = frozenset(('team', 'roleModels', 'reason', 'fusionPhases',
                           'countLocks', 'modelLocks', 'note', 'digest', 'confirmDigest'))
FORBIDDEN_PROPOSAL_KEYS = ((frozenset(S.DEFAULT) | frozenset(S.V13_KEYS)
                            | frozenset(('management', 'settings'))) - PROPOSAL_KEYS)
PLAN_FILE = '任务清单.json'
PROPOSAL_FILE = '主管提案.json'
ADJUST_PREVIEW_FILE = '主管调整预览.json'
ADJUST_LOG_FILE = '主管调整记录.json'
DISPATCH_FILE = '派发指令.json'
STATE_FILE = '派发进度.json'
LOCK_FILE = '.studio-dispatch.lock'


# --------------------------------------------------------------------------- 本地工具
def _save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.studio-mgr-')
    try:
        with os.fdopen(fd, 'w', encoding='utf8') as f:
            json.dump(value, f, ensure_ascii=False, allow_nan=False, indent=2)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _digest(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf8')).hexdigest()


def _int(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name}需要 {low}–{high} 的整数')
    return value


def _clean_proposal(raw, *, manual=False):
    if not isinstance(raw, dict):
        raise ValueError('主管提案必须是 JSON 字典')
    forbidden = FORBIDDEN_PROPOSAL_KEYS & set(raw)
    if forbidden:
        raise ValueError('提案禁止改写用户限额或开关：' + ','.join(sorted(forbidden)))
    unknown = set(raw) - PROPOSAL_KEYS
    if unknown:
        raise ValueError('提案含未知字段：' + ','.join(sorted(unknown)))
    if manual:
        strict = set(raw) & {'team', 'roleModels', 'fusionPhases', 'countLocks', 'modelLocks'}
        if strict:
            raise ValueError('manual 模式必须尊重原设置，提案不能改写分工、模型或融合阶段')
    return raw


def _load_models(path):
    if path is None:
        return None
    data = T._load(Path(path))
    if not isinstance(data, dict) or not isinstance(data.get('models'), list):
        raise ValueError('models 清单格式无效，应为 {available, models:[{provider,model,label}]}')
    routes = set()
    for row in data['models']:
        if isinstance(row, dict) and isinstance(row.get('provider'), str) and isinstance(row.get('model'), str):
            routes.add((row['provider'], row['model']))
    return dict(available=bool(data.get('available')), routes=routes)


def _clean_role_models(raw, models, mgmt, existing, auto_models=True, frozen_roles=()):
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError('roleModels 必须是岗位到模型的映射')
    patch = {}
    for job, spec in raw.items():
        if job not in ROLE_KEYS:
            raise ValueError('roleModels 含未知岗位：' + str(job))
        if not isinstance(spec, dict) or set(spec) - {'provider', 'model'}:
            raise ValueError('roleModels 仅支持 provider 与 model，不能携带凭据或命令')
        provider, model = spec.get('provider'), spec.get('model')
        if provider is None and model is None:
            patch[job] = None
            continue
        for key, value in (('provider', provider), ('model', model)):
            if not isinstance(value, str) or not value or value.strip() != value:
                raise ValueError(f'roleModels[{job}].{key} 无效')
            if not S._MODEL_ID.fullmatch(value) or S._MODEL_FORBIDDEN.search(value):
                raise ValueError(f'roleModels[{job}].{key} 含非法字符')
        patch[job] = dict(provider=provider, model=model)
    proposed_routes = [v for v in patch.values() if v is not None]
    if models is None and patch:
        raise ValueError('未提供 --models 授权清单，不能由提案修改或清除模型')
    if proposed_routes:
        if not models['available']:
            raise ValueError('未获取已授权模型列表，不能指定显式模型')
        for spec in proposed_routes:
            if (spec['provider'], spec['model']) not in models['routes']:
                raise ValueError(f"模型未授权：{spec['provider']}/{spec['model']}")
    existing = S._validate_role_models(existing or {})
    locked = set(mgmt['modelLocks'])
    for job in locked:
        if job in patch and patch[job] != existing.get(job):
            raise ValueError(f'{job} 的模型已锁定，不能由提案修改')
    for job in frozen_roles:
        if job in patch and patch[job] != existing.get(job):
            raise ValueError(f'{job} 已派发，不能替换原有模型')
    if not auto_models and patch:
        raise ValueError('autoModels=false 不允许主管修改、新增或清除任何岗位模型')
    merged = dict(existing)
    for job, spec in patch.items():
        if spec is None:
            merged.pop(job, None)
        else:
            merged[job] = spec
    merged = S._validate_role_models(merged)
    if merged and (not models or not models['available']):
        raise ValueError('存在已指定模型，须先读取当前授权清单；不会改用其他模型')
    if models is not None and models['available']:
        for job, spec in merged.items():
            if (spec['provider'], spec['model']) not in models['routes']:
                raise ValueError(f'最终模型未授权：{job}')
    return merged


def _validate_allocation(team, settings, mgmt, extra_seats=0):
    roles = normalize_team(team)
    total = validate_allocation(roles, {**settings, 'management': mgmt})
    limit = _int(settings.get('projectLimit', settings.get('maxAgents', 8)), 1, MAX_PROJECT, '项目总人数')
    if total + extra_seats > limit:
        raise ValueError(f'含主管及非复用额外融合席位共 {total + extra_seats} 人，超过项目人数上限 {limit}')
    return total


def _validate_locks(team, mgmt, settings):
    locks = mgmt['countLocks']
    if not locks:
        return
    explicit = settings.get('customTeam') or {}
    fallback = automatic_team(settings) if explicit == {} else normalize_team(explicit)
    for job in locks:
        expected = fallback[job]
        if team[job] != expected:
            raise ValueError(f'{job} 人数已锁定为 {expected}，主管提案不可修改')


def _validate_fusion_phases(raw, mgmt):
    if raw is None:
        return None
    if mgmt['fusionMode'] != 'auto':
        raise ValueError('仅 fusionMode=auto 时可在提案中指定 fusionPhases')
    if (not isinstance(raw, list) or not raw
            or any(not isinstance(p, str) or p not in FUSION_PHASES for p in raw)):
        raise ValueError('fusionPhases 必须是 prepare/design/build/review 的非空参与名单')
    if len(raw) != len(set(raw)):
        raise ValueError('fusionPhases 不能重复')
    return list(raw)


def _with_management(settings, mgmt):
    return {**settings, 'management': mgmt}


def _plan_with_management(brief, out, settings, team, size, data_version, camera=None):
    cfg = {**settings, 'management': normalize_management(settings.get('management')),
           'customTeam': team}
    return T.make_plan(brief, out, mode='custom', explicit_mode='custom', settings=cfg,
                       draftFocus=cfg.get('draftFocus','auto'),
                       reuse=cfg.get('reuse', 'mixed'), selection=cfg.get('selection', 'auto'),
                       size=size, data_version=data_version, camera=camera)


def _load_settings(args):
    if bool(args.studio) == bool(args.settings_file):
        raise ValueError('请在 --studio 与 --settings-file 中二选一')
    if args.studio:
        raw = S.Studio().execute('defaults', {})
    else:
        raw = T._load(Path(args.settings_file))
    if not isinstance(raw, dict):
        raise ValueError('设置文件必须是 JSON 字典')
    raw.pop('presets', None)
    try:
        settings = S._settings(raw, extended=True)
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError('工坊设置无效：' + str(exc)) from exc
    return settings, settings['management'], 'management' in raw


def _base_settings(settings):
    keys = ('maxAgents', 'projectLimit', 'autoBatch', 'tokenBudget', 'roleModels', 'customTeam', *T.RUN_KEYS,
            'reuse', 'selection', 'research', 'retries', 'extract', 'memory', 'split')
    return {k: settings.get(k) for k in keys}


# --------------------------------------------------------------------------- propose
def propose(args):
    out = Path(args.out).resolve()
    if (out/STATE_FILE).exists() or (out/LOCK_FILE).exists():
        raise ValueError('该项目已开工。调整分工请用 adjust；新项目请使用新目录。')
    brief = args.brief
    if not isinstance(brief, str) or not brief.strip():
        raise ValueError('brief 不能为空')
    size = T.check_volume([int(v) for v in args.size.split(',')])
    settings, mgmt_raw, had_management = _load_settings(args)
    smart = settings.get('mode')=='smart' or getattr(args,'smart',False)
    within = getattr(args,'within',None)
    if within is not None:
        if not smart or not 1<=within<=settings['projectLimit']:
            raise ValueError('仅智能组队可指定不超过原项目上限的重排人数')
        settings = {**settings,'projectLimit':within}
    if smart:
        # This is a per-project override. Do not mutate the saved manual team or locks.
        mgmt_raw=normalize_management({**mgmt_raw,'mode':'assisted'})
    mode = mgmt_raw['mode']
    proposal = _clean_proposal(T._load(Path(args.proposal)) if args.proposal else {}, manual=(mode == 'manual'))
    routing=args.routing
    strategy=settings.get('modelPolicy')
    if strategy=='default':settings={**settings,'roleModels':{},'seatModels':{}}
    if strategy and proposal.get('roleModels'):
        if routing:raise ValueError('请勿同时在人数提案与选模建议中指定岗位模型')
        routing=dict(roleModels=proposal.pop('roleModels'),reason=proposal.get('reason',''))
    models = _load_models(args.models)
    if mode != 'manual' and not args.proposal:
        raise ValueError(f'{mode} 模式需要主管提案 --proposal')
    reason = proposal.get('reason', '')
    if mode != 'manual' and (not isinstance(reason, str) or not 40 <= len(reason.strip()) <= 600):
        raise ValueError('主管提案 reason 需为 40–600 字的文字说明')
    reason = reason.strip() if isinstance(reason, str) else 'manual 模式沿用原设置'

    if mode == 'manual':
        legacy = not had_management and not (S.V13_KEYS & set(settings))
        if legacy:
            team = normalize_team({'designers': 1}) if settings.get('maxAgents', 6) >= 2 else normalize_team({})
        else:
            team = normalize_team(settings.get('customTeam') or {}) if settings.get('customTeam') else automatic_team(settings)
        role_models = _clean_role_models({}, models, mgmt_raw, settings.get('roleModels', {}))
        fusion_phases = None
        mgmt = mgmt_raw
    else:
        fusion_phases = _validate_fusion_phases(proposal.get('fusionPhases'), mgmt_raw)
        mgmt = normalize_management({**mgmt_raw, **({'fusionPhases': fusion_phases} if fusion_phases else {})})
        team = normalize_team(proposal.get('team'))
        if smart and not any(team.values()):
            raise ValueError('智能组队不能悄悄退回单人建造，请重新提案或明确选择单人建造')
        _validate_locks(team, mgmt, settings)
        existing_models = settings.get('roleModels', {})
        role_models = _clean_role_models(proposal.get('roleModels'), models, mgmt, existing_models,
                                         auto_models=mgmt['autoModels'])
        summary = management_summary(team, _with_management(settings, mgmt))
        _validate_allocation(team, settings, mgmt, summary.get('extraSeats', 0))
        # 提案里的锁仅记录为建议，绝不改写已存用户设置
        locks_suggested = {key: proposal.get(key) for key in ('countLocks', 'modelLocks') if key in proposal}
        if locks_suggested:
            proposal = dict(proposal, proposedLocks=locks_suggested)

    merged_settings = _with_management({**settings, 'roleModels': role_models}, mgmt)
    merged_settings['draftFocus']=args.draft_focus
    if strategy or routing or settings.get('seatModels'):
        merged_settings=routes.apply(merged_settings,team,args.models,routing)
        role_models=merged_settings['roleModels']
    for private_key in ('github','selected'):
        merged_settings.pop(private_key,None)
    summary = management_summary(team, merged_settings)
    digest = _digest(dict(kind='propose', brief=brief.strip(), size=size, data_version=args.data_version,
                          mode=mode, base=_base_settings(settings), management=mgmt,
                          team=team, roleModels=role_models, reason=reason,draftFocus=merged_settings.get('draftFocus'),
                          seatModels=merged_settings.get('seatModels',{}),modelRouting=merged_settings.get('modelRouting')))
    if 'digest' in proposal and proposal['digest'] != digest:
        raise ValueError('提案摘要与当前内容不一致，请重新预览确认')
    budget = settings.get('tokenBudget', 0)
    estimate = summary['tokenEstimate']
    if budget and estimate > budget:
        status = 'askBudget' if mgmt['askBudget'] else 'budget'
        result = dict(status=status, mode=mode, digest=digest, team=team, roleModels=role_models,
                      reason=reason, summary=summary, budget=budget, needed=estimate,
                      proposalFile=PROPOSAL_FILE, taskList=None, taskListWritten=False,
                      message='估算超过硬预算，不能开工；请用户调整预算或缩减团队')
        _save(out / PROPOSAL_FILE, dict(result, schema='mc-studio/manager-proposal/1',
                                        brief=brief.strip(), size=list(size), data_version=args.data_version,
                                        settings=merged_settings))
        return result

    if mode == 'assisted':
        prior_path = out / PROPOSAL_FILE
        prior = T._load(prior_path) if prior_path.is_file() else {}
        if not args.confirmed:
            status = 'preview'
        else:
            if prior.get('status') != 'preview' or prior.get('digest') != digest:
                raise ValueError('辅助模式确认必须绑定同一预览提案摘要，请先预览')
            status = 'confirmed'
    elif mode == 'auto':
        status = 'ready'
    else:
        status = 'manual'

    write_plan = status in ('confirmed', 'ready', 'manual')
    plan = _plan_with_management(brief.strip(), out, merged_settings, team, size, args.data_version)
    gaps=T.tiers.shortages(plan)
    if write_plan:
        _save(out / PLAN_FILE, plan)
        _save(out / DISPATCH_FILE, T.staged_dispatch(plan))
    result = dict(status=status, mode=mode, digest=digest, team=team, roleModels=role_models,
                  seatModels=merged_settings.get('seatModels',{}),modelRouting=merged_settings.get('modelRouting'),
                  construction=len(plan['builders']),shortages=gaps,choices=T.tiers.CHOICES if gaps else [],
                  reason=reason, summary=summary, settings=merged_settings,
                  proposalFile=PROPOSAL_FILE,
                  taskList=PLAN_FILE if write_plan else None,
                  taskListWritten=write_plan,
                  planDigest=T._sha256(out / PLAN_FILE) if write_plan else None,
                  message=('辅助模式仅预览，未生成可执行任务清单' if status == 'preview'
                           else '已按主管提案生成项目' if status in ('confirmed', 'ready')
                           else 'manual 模式沿用原设置'))
    _save(out / PROPOSAL_FILE, dict(result, schema='mc-studio/manager-proposal/1',
                                    brief=brief.strip(), size=list(size), data_version=args.data_version,
                                    proposedLocks=proposal.get('proposedLocks', {})))
    return result


# --------------------------------------------------------------------------- adjust
def _members(plan):
    result = {}
    for key in ('roles', 'builders', 'integrators', 'reviewers'):
        for m in plan.get(key, []):
            result[m['role']] = m
    return result


def _state_issued(state, members):
    """已派角色与已开阶段；缺少派发记录时拒绝调整，避免误动已开工部分。"""
    if not isinstance(state.get('issued'), list) or not isinstance(state.get('startedStages'), list):
        raise ValueError('派发进度缺少 issued/startedStages 记录，无法安全调整')
    issued = [r for r in state['issued'] if isinstance(r, str)]
    started = [s for s in state['startedStages'] if isinstance(s, str)]
    return issued, started


def adjust(args):
    out = Path(args.out).resolve()
    plan_path = out / PLAN_FILE
    state_path = out / STATE_FILE
    if not plan_path.is_file() or not state_path.is_file():
        raise ValueError('调整只适用于已开工项目（需有任务清单与派发进度）')
    lock = out / LOCK_FILE
    lock.touch(exist_ok=False)
    try:
        plan = T._load(plan_path)
        if not plan.get('extended') or plan.get('schema') != T.SCHEMA_PLAN:
            raise ValueError('调整仅支持新版扩展项目')
        state = T._load(state_path)
        if state.get('plan') != T._sha256(plan_path):
            raise ValueError('派发进度与任务清单不一致，请先同步')
        cfg = plan['settings']
        mgmt = normalize_management(cfg.get('management'))
        if not mgmt['dynamic'] or mgmt['mode'] == 'manual':
            raise ValueError('仅 dynamic=true 且非 manual 模式允许动态调整')
        raw = _clean_proposal(T._load(Path(args.proposal)), manual=False)
        models = _load_models(args.models)
        reason = raw.get('reason', '')
        if not isinstance(reason, str) or not 10 <= len(reason.strip()) <= 600:
            raise ValueError('调整提案 reason 需为 10–600 字的文字说明')
        reason = reason.strip()

        members = _members(plan)
        issued, started = _state_issued(state, members)
        issued_set, started_set = set(issued), set(started)
        current_team = normalize_team(cfg['team'])
        target_team = normalize_team(raw.get('team'))
        fusion_issued = any(r.startswith(('integrators', 'fusion-')) for r in issued_set)
        if raw.get('roleModels') and cfg.get('modelPolicy') in ('default','manual'):
            raise ValueError('当前模型策略不允许 AI 改动岗位模型')
        last_stage=max((T.EXTENDED_STAGES.index(s) for s in started_set if s in T.EXTENDED_STAGES),default=-1)
        role_models = _clean_role_models(raw.get('roleModels'), models, mgmt, cfg.get('roleModels', {}),
                                         auto_models=mgmt['autoModels'],
                                         frozen_roles=({members[r]['job'] for r in issued_set if r in members}
                                                       | ({'integrators'} if fusion_issued else set())))
        new_fusion = _validate_fusion_phases(raw.get('fusionPhases'), mgmt)
        if new_fusion is None:
            new_fusion = cfg['management'].get('fusionPhases')
        if new_fusion!=mgmt.get('fusionPhases') and fusion_issued:
            raise ValueError('融合已开始，不能改变已确认的融合范围')
        updated_mgmt = normalize_management({**mgmt, **({'fusionPhases': list(new_fusion)} if new_fusion else {})})
        new_cfg = _with_management({**cfg, 'team': target_team, 'roleModels': role_models,
                                    'customTeam': target_team}, updated_mgmt)
        if 'modelPolicy' in cfg or cfg.get('seatModels'):
            # Re-check every explicit seat against current grants. Do not auto-reroute
            # existing members on a size-only adjustment, even if rates have changed.
            checked=routes.recommend({**new_cfg,'modelPolicy':'manual'},target_team,args.models)
            new_cfg['modelRouting']=dict(modelPolicy=cfg.get('modelPolicy','legacy'),summary=checked['summary'],reason=reason)

        added = {}
        for job in ROLE_KEYS:
            old, new = current_team[job], target_team[job]
            if new < old:
                raise ValueError(f'{job} 不能减少已规划人数（{old}→{new}）')
            if new == old:
                continue
            if job in mgmt['countLocks']:
                raise ValueError(f'{job} 人数已锁定，不能调整')
            stage = JOB_STAGE[job]
            existing_roles = [r['role'] for r in members.values() if r['job'] == job]
            if T.EXTENDED_STAGES.index(stage)<last_stage or (old==0 and stage in started_set):
                raise ValueError(f'{stage} 阶段已开工或已融合，不能从无到有补上 {job}')
            if job == 'integrators' and ('integrate' in started_set or fusion_issued
                                         or any(r in issued_set for r in existing_roles)):
                raise ValueError('融合已派发，不能新增或替换融合师')
            if old == 0 and not mgmt['addRoles']:
                raise ValueError('addRoles=false 不允许中途启用原本为 0 的岗位：' + job)
            if stage in started_set:
                unissued = [r for r in existing_roles if r not in issued_set]
                if not unissued:
                    raise ValueError(f'{stage} 阶段已开工且无未派席位，不能新增 {job}')
            added[job] = new - old

        old_summary = management_summary(current_team, _with_management(cfg, mgmt))
        new_summary = management_summary(target_team, new_cfg)
        _validate_allocation(target_team, settings=cfg, mgmt=updated_mgmt,
                             extra_seats=new_summary.get('extraSeats', 0))
        charged = max(state.get('spent', 0), state.get('reserved', LEAD_ESTIMATE))
        delta = max(0, new_summary['tokenEstimate'] - old_summary['tokenEstimate'])
        budget = cfg.get('tokenBudget', 0)
        digest = _digest(dict(kind='adjust', plan=state['plan'], team=target_team,
                              roleModels=role_models, reason=reason, fusionPhases=new_fusion,
                              management=updated_mgmt))
        if 'digest' in raw and raw['digest'] != digest:
            raise ValueError('调整提案摘要与当前内容不一致')
        needed = max(new_summary['tokenEstimate'], charged + delta)
        if budget and needed > budget:
            status = 'askBudget' if mgmt['askBudget'] else 'budget'
            return dict(status=status, mode=mgmt['mode'], digest=digest, budget=budget,
                        charged=charged, delta=delta, needed=needed,
                        calls=[], stateUpdated=False,
                        message='新增人手将超过硬预算，未执行调整')

        if mgmt['mode'] == 'assisted':
            prior_path = out / ADJUST_PREVIEW_FILE
            prior = T._load(prior_path) if prior_path.is_file() else {}
            if not args.confirmed:
                _save(prior_path, dict(schema='mc-studio/manager-adjust-preview/1', status='preview',
                                       digest=digest, team=target_team, roleModels=role_models,
                                       reason=reason, added=added, charged=charged, delta=delta,
                                       summary=new_summary))
                return dict(status='preview', mode='assisted', digest=digest, team=target_team,
                            roleModels=role_models, added=added, charged=charged, delta=delta,
                            summary=new_summary, calls=[], stateUpdated=False,
                            message='辅助模式仅预览调整，未改动任务与进度')
            if prior.get('status') != 'preview' or prior.get('digest') != digest:
                raise ValueError('辅助模式确认必须绑定同一预览摘要，请先预览调整')

        new_plan = _plan_with_management(plan['brief'], out, new_cfg, target_team, tuple(plan['size']),
                                         plan['data_version'], camera=plan.get('camera'))
        fresh_members = _members(new_plan)
        for role in issued_set:
            if role in members:
                if role not in fresh_members:
                    raise ValueError('调整会移除已派角色：' + role)
                before, after = members[role], fresh_members[role]
                identity = ('role', 'agent', 'job', 'kind', 'owned_files')
                if any(before.get(k) != after.get(k) for k in identity):
                    raise ValueError('调整会改变已派角色身份：' + role)
        _save(plan_path, new_plan)
        _save(out / DISPATCH_FILE, T.staged_dispatch(new_plan))
        state['plan'] = T._sha256(plan_path)
        state.setdefault('issued', list(issued))
        state.setdefault('startedStages', list(started))
        _save(state_path, state)
        record = dict(schema='mc-studio/manager-adjustment/1', digest=digest, reason=reason,
                      team=target_team, roleModels=role_models, added=added,
                      charged=charged, delta=delta, summary=new_summary,
                      planDigest=state['plan'])
        log_path = out / ADJUST_LOG_FILE
        history = T._load(log_path) if log_path.is_file() else []
        if not isinstance(history, list):
            history = []
        history.append(record)
        _save(log_path, history)
        calls = [dict(role=c['role'],stage=stage) for stage in T.EXTENDED_STAGES for c in T.dispatch_calls(new_plan, stage=stage)
                 if c['role'] not in issued_set]
        return dict(status='adjusted', mode=mgmt['mode'], digest=digest, team=target_team,
                    roleModels=role_models, added=added, charged=charged, delta=delta,
                    summary=new_summary, planDigest=state['plan'], dispatchFile=DISPATCH_FILE,
                    calls=calls, stateUpdated=True, message='已安全更新后续派发计划，未改动已派岗位与进度')
    finally:
        lock.unlink(missing_ok=True)


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    pr = sub.add_parser('propose', help='校验主管提案并生成项目')
    pr.add_argument('--out', type=Path, required=True)
    pr.add_argument('--brief', required=True)
    pr.add_argument('--size', required=True, help='X,Y,Z')
    pr.add_argument('--data-version', type=int, required=True)
    src = pr.add_mutually_exclusive_group(required=True)
    src.add_argument('--studio', action='store_true', help='读取本机 Studio().execute("defaults",{})')
    src.add_argument('--settings-file', type=Path)
    pr.add_argument('--proposal', type=Path)
    pr.add_argument('--models', type=Path)
    pr.add_argument('--routing',type=Path,help='独立项目选模建议（不改人数）')
    pr.add_argument('--draft-focus',choices=('auto','massing','layout','detail'),default='auto',help='主管内部设计目的')
    pr.add_argument('--confirmed', action='store_true')
    pr.add_argument('--smart',action='store_true',help='本次选择智能组队，强制提案预览与确认，不改个人设置')
    pr.add_argument('--within',type=int,help='仅本次重排时限制总人数，不能提高项目上限')
    ad = sub.add_parser('adjust', help='动态调整未派发工作')
    ad.add_argument('--out', type=Path, required=True)
    ad.add_argument('--proposal', type=Path, required=True)
    ad.add_argument('--models', type=Path)
    ad.add_argument('--confirmed', action='store_true')
    args = p.parse_args(argv)
    try:
        result = propose(args) if args.command == 'propose' else adjust(args)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(str(exc)[:480], file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
