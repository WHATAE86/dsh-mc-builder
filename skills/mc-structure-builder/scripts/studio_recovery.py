"""Quota failures, bounded retries, explicit handoff and project checkpoints.

The lead supplies actual tool results. This module never guesses quota, starts a
model or calls an agent. Authorization alone never proves that credits remain.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import os
import re
from pathlib import Path
import tempfile

import studio_routes as routes
import studio_team as team
from studio_budget import RATES

STATE = '派发进度.json'
KINDS = ('transient', 'rate_limit', 'exhausted', 'interrupted', 'unavailable',
         'permission', 'invalid', 'unknown')
AGENT_STATES = ('not_started', 'failed', 'inactive', 'running', 'unknown', 'unavailable')
STOPPED_STATES = ('not_started', 'failed', 'inactive', 'unavailable')
LABELS = {
    'transient': '临时网络或服务错误', 'rate_limit': '请求频率或配额限制',
    'exhausted': '模型额度或余额不足', 'interrupted': '任务已中断或退出',
    'unavailable': '子智能体当前不可用', 'permission': '权限或授权不足',
    'invalid': '任务或参数有误', 'unknown': '未能判断的调用错误',
}


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(value):
    return value.isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def _seconds(value):
    stamp = _now() + datetime.timedelta(seconds=value)
    return _iso(stamp)


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     allow_nan=False, separators=(',', ':')).encode('utf8')).hexdigest()


def _save(out, state):
    out = Path(out).resolve()
    fd, name = tempfile.mkstemp(dir=out, prefix='.recovery-')
    try:
        with os.fdopen(fd, 'w', encoding='utf8') as stream:
            json.dump(state, stream, ensure_ascii=False, allow_nan=False, indent=2)
        os.replace(name, out / STATE)
    finally:
        Path(name).unlink(missing_ok=True)


def _data(out):
    out = Path(out).resolve()
    import studio_run as run
    plan = run._plan(out)
    state = team._load(out / STATE) if (out / STATE).is_file() else {}
    if state and 'plan' not in state:
        raise ValueError('派发进度缺少任务清单摘要，不能安全恢复')
    state.setdefault('plan', team._sha256(out / '任务清单.json'))
    state.setdefault('spent', 0)
    state.setdefault('reserved', 6000)
    state.setdefault('pending', [])
    if state['plan'] != team._sha256(out / '任务清单.json'):
        raise ValueError('任务清单已经变化，请另建项目，不要覆盖原进度')
    if not isinstance(state['pending'], list) or any(not isinstance(r, str) for r in state['pending']):
        raise ValueError('派发进度中的在途名单无效')
    state.setdefault('recovery', {})
    state.setdefault('transfers', {})
    state.setdefault('lastCalls', {})
    state.setdefault('reservations', {})
    if not all(isinstance(state[k], dict) for k in ('recovery', 'transfers', 'lastCalls', 'reservations')):
        raise ValueError('故障接管记录格式无效')
    return out, plan, state


def _members(plan):
    return {m['role']: m for group in ('roles', 'integrators', 'builders', 'reviewers')
            for m in plan.get(group, [])}


def _safe_path(out, rel):
    path = out / team._safe_rel(rel)
    current = path
    while current != out:
        if current.is_symlink() or getattr(current, 'is_junction', lambda: False)():
            raise ValueError(f'拒绝通过链接访问：{rel}')
        current = current.parent
    if not path.resolve().is_relative_to(out):
        raise ValueError(f'路径不在项目内：{rel}')
    return path


def _stage_path(out, member, stage=None):
    if stage and stage.startswith('fusion-'):
        import studio_fusion as panel
        return _safe_path(out, panel._report_rel(stage.removeprefix('fusion-'), member['role']))
    return _safe_path(out, member['owned_files'][0])


def _delivered(out, member, plan, stage=None):
    import studio_run as run
    try:
        if stage and stage.startswith('fusion-'):
            import studio_fusion as panel
            path = _stage_path(out, member, stage)
            if not path.is_file():
                return False
            data = team._load(path)
            return bool(isinstance(data, dict) and data.get('schema') == panel.SCHEMA_FUSION_REPORT
                        and data.get('phase') == stage.removeprefix('fusion-')
                        and data.get('role') == member['role']
                        and data.get('files_written') == [panel._report_rel(stage.removeprefix('fusion-'), member['role'])])
        return bool(run._ready(out, member, plan))
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return False


def classify(value):
    text = str(value or '').lower()
    if value in KINDS:
        return value
    if re.search(r'额度|余额|积分|credit|balance|insufficient.quota|billing|quota.exceeded', text):
        return 'exhausted'
    if re.search(r'429|rate.limit|too many|限流|请求频繁|qps|rpm|并发限制', text):
        return 'rate_limit'
    if re.search(r'time.?out|timed out|network|connection|econn|socket|temporary|502|503|504|网络|超时|暂时', text):
        return 'transient'
    if re.search(r'401|403|permission|unauthori[sz]ed|forbidden|permission', text):
        return 'permission'
    if re.search(r'invalid|bad request|not found|404|参数|文件损坏', text):
        return 'invalid'
    return 'unknown'


def record(out, role, reason, *, category=None, stopped=None, agent_state=None, stage=None):
    """Record sanitized evidence. The caller must have an actual failure report."""
    out, plan, state = _data(out)
    members = _members(plan)
    if role not in members:
        raise ValueError('只能记录任务清单内的岗位故障')
    dispatched = role in state.get('lastCalls', {}) or role in state['pending'] or role in state.get('issued', [])
    if not dispatched:
        raise ValueError('该岗位尚未真实派发，不能登记调用故障')
    if not str(reason or '').strip():
        raise ValueError('必须提供真实失败摘要')
    category = classify(category or str(reason)[:4000])
    if type(stopped) is not bool or agent_state not in AGENT_STATES:
        raise ValueError('必须明确原任务是否已停止，并提供宿主实际状态')
    if stopped and agent_state not in STOPPED_STATES:
        raise ValueError('只有未启动、失败或已停止的成员可以进入接管')
    if category in ('exhausted', 'unavailable', 'permission', 'invalid') and not stopped:
        raise ValueError('额度或权限错误不能同时声称仍在运行')
    previous = state.get('recovery', {}).get(role, {})
    stage_for_file = stage or previous.get('stage') or members[role]['stage']
    if _delivered(out, members[role], plan, stage_for_file):
        raise ValueError('该岗位已经有有效成果，不应按失败重做')
    attempt = int(previous.get('attempt', 0)) + 1
    retries = int(previous.get('retries', 0))
    same = previous.get('category') == category
    if category in ('transient', 'rate_limit', 'interrupted'):
        retries = previous.get('retries', 0) + 1 if same else 1
    if retries > 2:
        category = 'exhausted'
    retryable = category in ('transient', 'rate_limit', 'interrupted')
    event = dict(category=category, label=LABELS[category], role=role, agentState=agent_state,
                 stage=stage_for_file,
                 attempt=attempt, retries=retries, stopped=stopped,
                 nextAttempt=_seconds(15 * 2 ** min(retries, 2)) if retryable and stopped else None)
    state.setdefault('recovery', {})[role] = event
    state['pending'] = [r for r in state['pending'] if r != role] if stopped else state['pending']
    state.setdefault('transfers', {}).pop(role, None)
    reserved = state.get('reservations', {}).pop(role, 0)
    if reserved:
        state['reserved'] = max(state['spent'], state['reserved'] - reserved)
    state.setdefault('recoveryLog', []).append(dict(time=_iso(_now()), **event))
    state['recoveryLog'] = state['recoveryLog'][-48:]
    state['failure'] = event
    if isinstance(state.get('timing'), dict):
        state['timing']['partial'] = True
    _save(out, state)
    return dict(status='recovery_required' if stopped else 'waiting', role=role,
                category=category, message=LABELS[category], attempt=attempt,
                stopped=stopped, completed=_counts(out, plan, state)['completed'])


def mark_unavailable(out, reason, *, agent_state='unavailable'):
    """Record a project-wide delegation outage without claiming that in-flight seats stopped."""
    out, plan, state = _data(out)
    if agent_state not in STOPPED_STATES:
        raise ValueError('全量不可用必须提供已停止的宿主状态')
    category = classify(reason)
    if category not in ('unavailable', 'exhausted', 'permission'):
        category = 'unavailable'
    event = dict(category=category, label=LABELS[category], agentState=agent_state,
                 stopped=True, time=_iso(_now()), reason='已分类，未保存原始响应')
    state['projectFailure'] = event
    state.setdefault('recoveryLog', []).append(dict(action='project_unavailable', **event))
    state['recoveryLog'] = state['recoveryLog'][-48:]
    _save(out, state)
    return dict(status='project_unavailable', category=category, message=LABELS[category],
                counts=_counts(out, plan, state))


def clear_project_failure_state(state):
    """A live delegation capability ends a project-wide outage; seat events remain."""
    if not state.get('projectFailure'):
        return False
    state.setdefault('recoveryLog', []).append(dict(
        time=_iso(_now()), action='project_recovered',
        category=state['projectFailure'].get('category')))
    state['recoveryLog'] = state['recoveryLog'][-48:]
    state.pop('projectFailure', None)
    return True


def recovered(out):
    out, plan, state = _data(out)
    changed = clear_project_failure_state(state)
    if changed:
        _save(out, state)
    return dict(status='project_recovered' if changed else 'continue',
                counts=_counts(out, plan, state))


def _counts(out, plan, state):
    members = _members(plan)
    def stage_of(role):
        return (state.get('recovery', {}).get(role) or {}).get('stage')
    done = [r for r, m in members.items() if _delivered(out, m, plan, stage_of(r))]
    broken = [r for r, m in members.items() if _broken(out, m, plan, stage_of(r)) and r not in done]
    stopped = [r for r, e in state.get('recovery', {}).items() if e.get('stopped') and r not in done]
    pending = [r for r in state['pending'] if r not in done and r not in stopped]
    missing = [r for r in members if r not in done + broken + stopped + pending]
    return dict(total=len(members), completed=len(done), delivered=done,
                broken=broken, stopped=stopped, unreturned=pending, missing=missing,
                spent=state['spent'], reserved=state['reserved'])


def status(out):
    out, plan, state = _data(out)
    members = _members(plan)
    rows = []
    for role, member in members.items():
        event = state.get('recovery', {}).get(role, {})
        stage = event.get('stage')
        path = _stage_path(out, member, stage)
        if _delivered(out, member, plan, stage):
            label = '已完成'
        elif path.is_file():
            label = '文件损坏或格式不符'
        elif event.get('stopped'):
            label = '已停止：' + event['label']
        elif role in state['pending']:
            label = '尚未返回，未证明已停止'
        else:
            label = '未交付'
        row = dict(role=role, stage=stage or member['stage'], status=label,
                   agent=member['agent'], file=path.relative_to(out).as_posix())
        if role in state.get('transfers', {}):
            row['transfer'] = {k: state['transfers'][role].get(k) for k in
                               ('kind', 'agent', 'stage', 'dispatched', 'completed')}
        rows.append(row)
    counts = _counts(out, plan, state)
    next_step = lead_step(out, plan, state) or blocked(out, plan, state) or dict(status='continue')
    return dict(status='checkpoint', schema='mc-studio/recovery/1',
                plan=state['plan'], counts=counts, members=rows,
                next=next_step, history=state.get('recoveryLog', [])[-8:])


def blocked(out, plan, state):
    """A known failed seat cannot silently become an ordinary pending seat."""
    project = state.get('projectFailure')
    if project and project.get('stopped'):
        members = _members(plan)
        waiting = [r for r in state['pending']
                   if not _delivered(out, members[r], plan, (state.get('recovery', {}).get(r) or {}).get('stage'))]
        missing = [r for r, m in members.items()
                   if not _delivered(out, m, plan, (state.get('recovery', {}).get(r) or {}).get('stage'))
                   and r not in state['pending']
                   and r not in state.get('transfers', {})]
        broken = [r for r in missing if _broken(out, members[r], plan,
                                                (state.get('recovery', {}).get(r) or {}).get('stage'))]
        if broken:
            return dict(status='recovery_required', calls=[], role=broken[0],
                        category='invalid', message='存在损坏文件，请先隔离保留再接管。',
                        options=['quarantine', 'pause'], pending=waiting, broken=broken)
        lead_missing = [r for r in missing if members[r]['kind'] not in ('integrate', 'review')]
        if lead_missing:
            return dict(status='recovery_required', calls=[], role=lead_missing[0],
                        category=project['category'], message=project['label'],
                        options=['preview_lead_takeover', 'pause'], pending=waiting,
                        missing=lead_missing)
        if missing:
            return dict(status='pause', calls=[], category=project['category'],
                        message='融合或独立验收缺失，不能由主管冒充；请等待恢复或暂停。',
                        options=['pause'], pending=waiting, missing=missing)
    for role, event in state.get('recovery', {}).items():
        transfer = state.get('transfers', {}).get(role, {})
        stage = event.get('stage')
        if not event.get('stopped') or _delivered(out, _members(plan)[role], plan, stage):
            continue
        if transfer.get('kind') == 'lead' and transfer.get('dispatched') and not transfer.get('completed'):
            continue
        if transfer.get('dispatched'):
            continue
        wait = 0
        if event.get('nextAttempt'):
            try:
                wait = max(0, int((datetime.datetime.fromisoformat(event['nextAttempt'].replace('Z', '+00:00')) - _now()).total_seconds()))
            except ValueError:
                pass
        broken = _broken(out, _members(plan)[role], plan, stage)
        return dict(status='retry_later' if wait else 'recovery_required', calls=[],
                    role=role, category=event['category'], message=event['label'],
                    waitSeconds=wait, nextAttempt=event.get('nextAttempt'),
                    options=(['quarantine', 'pause'] if broken else
                             ['preview_retry', 'preview_subagent', 'preview_lead', 'pause']
                             if event['category'] in ('transient', 'rate_limit', 'interrupted') else
                             ['preview_subagent', 'preview_lead', 'pause']))
    return None


def lead_step(out, plan, state):
    for role, transfer in state.get('transfers', {}).items():
        if transfer.get('kind') == 'lead' and not transfer.get('completed'):
            member = _members(plan)[role]
            calls = [c for c in team.dispatch_calls(plan, stage=transfer['stage']) if c['role'] == role]
            if not calls:
                raise ValueError('主管接管阶段没有对应任务')
            call = calls[0]
            if transfer['stage'] == 'design':
                import studio_rounds as rounds
                call = rounds.route_batch(out, plan, state, 'design', [call])[0]
            if transfer['stage'] == 'build':
                import studio_zones as zones
                call = zones.augment(out, plan, call)
            prompt = call['args'].get('prompt') or call['args'].get('message', '')
            return dict(status='lead_resume', calls=[], role=role, stage=transfer['stage'],
                        scope=transfer.get('scope', []), file=member['owned_files'][0],
                        prompt=prompt,
                        message='主管按原区域与原任务接管缺失部分。不能把这称为独立验收。')
    return None


def lead_plan(out):
    """Preview one user decision for every undispatched seat the lead may safely take over."""
    out, plan, state = _data(out)
    project = state.get('projectFailure')
    if not project or not project.get('stopped'):
        raise ValueError('尚未记录子智能体整体不可用，不能批量接管')
    members = _members(plan)
    roles = [r for r, m in members.items()
             if not _delivered(out, m, plan, (state.get('recovery', {}).get(r) or {}).get('stage'))
             and r not in state['pending']
             and r not in state.get('transfers', {}) and m['kind'] not in ('integrate', 'review')
             and not _broken(out, m, plan, (state.get('recovery', {}).get(r) or {}).get('stage'))]
    if not roles:
        return dict(status='nothing_to_takeover', kind='lead', roles=[], files={},
                    message='没有可由主管安全接管的未派工作；融合和独立验收仍需真实成员。')
    charges = {role: RATES[members[role]['stage']] for role in roles}
    additional = sum(charges.values())
    charged = max(state['spent'], state['reserved'])
    budget = plan['settings'].get('tokenBudget', 0)
    if budget and charged + additional > budget:
        return dict(status='budget', kind='lead', roles=roles, files={},
                    charges=charges, estimatedAdditionalReservation=additional,
                    needed=charged + additional, budget=budget,
                    message='主管批量接管会超过项目 Token 预算，未批准任何接管。')
    proposal = dict(status='confirmation_required', kind='lead', roles=roles,
                    files={r: members[r]['owned_files'][0] for r in roles},
                    charges=charges, estimatedAdditionalReservation=additional,
                    message='主管只接管尚未派发且缺失的工作；已派成员继续等待真实回执，融合与独立验收不接管。')
    proposal['digest'] = _digest(dict(plan=state['plan'], project=project, **proposal))
    return proposal


def activate_lead(out, digest=None, *, confirmed=False):
    out, plan, state = _data(out)
    proposal = lead_plan(out)
    if proposal['status'] in ('nothing_to_takeover', 'budget'):
        return proposal
    if confirmed is not True:
        return proposal
    if digest != proposal['digest']:
        raise ValueError('主管接管范围已经变化，请重新核对摘要')
    for role in proposal['roles']:
        member = _members(plan)[role]
        state.setdefault('transfers', {})[role] = dict(
            kind='lead', stage=member['stage'], agent='lead', scope=scope(out, plan, member),
            route={}, reuse=False, dispatched=False, completed=False, digest=digest)
        state.setdefault('reservations', {})[role] = proposal['charges'][role]
    state['reserved'] = max(state['spent'], state['reserved']) + proposal['estimatedAdditionalReservation']
    state['projectFailure']['authorized'] = digest
    state.setdefault('recoveryLog', []).append(dict(time=_iso(_now()), action='authorize_lead',
                                                    roles=proposal['roles'], digest=digest))
    _save(out, state)
    return dict(proposal, status='approved')


def _broken(out, member, plan, stage=None):
    try:
        path = _stage_path(out, member, stage)
    except (OSError, ValueError):
        return True
    return path.is_file() and not _delivered(out, member, plan, stage)


def _call(out, plan, state, role, kind, *, routing=None, reuse=False):
    import studio_run as run
    member = _members(plan)[role]
    failure = state.get('recovery', {}).get(role)
    if not failure:
        raise ValueError('该岗位没有已确认的故障记录')
    stage = failure.get('stage') or member['stage']
    previous = state.get('lastCalls', {}).get(role, {})
    if kind == 'retry' and not reuse:
        reuse = previous.get('tool') in ('subagent', 'send_message') and bool(
            previous.get('args', {}).get('name') or previous.get('args', {}).get('agent'))
    if stage.startswith('fusion-'):
        phase = stage.removeprefix('fusion-')
        import studio_fusion as panel
        mgmt = panel._management(plan)
        scopes = set(mgmt['fusionScopes']) & set(panel.PHASE_SCOPES[phase])
        digest = panel._sources(out, plan, phase, scopes)
        if kind == 'subagent' and not reuse:
            state.setdefault('fusion', {}).setdefault('first', {}).pop(role, None)
        call = panel._dispatch_calls(plan, state, phase, [member], scopes, digest, mgmt)[0]
    else:
        calls = [c for c in team.dispatch_calls(plan, stage=stage) if c['role'] == role]
        if not calls:
            raise ValueError('该阶段没有可接替的任务')
        call = calls[0]
        if stage == 'design':
            import studio_rounds as rounds
            level = rounds.quality_for(out, plan, role)
            call['args']['prompt'] = call['args']['prompt'].replace(
                'blocks<=200000', f'blocks<={rounds.QUALITY_LIMITS[level]}')
            current = state.get('designRound')
            if kind == 'subagent' and isinstance(current, dict) and role in current.get('reuse', []):
                current['reuse'] = [r for r in current['reuse'] if r != role]
            call = rounds.route_batch(out, plan, state, 'design', [call])[0]
        elif stage == 'build':
            import studio_zones as zones
            call = zones.augment(out, plan, call)
    if reuse:
        target = previous.get('args', {}).get('name') or previous.get('args', {}).get('agent')
        if previous.get('tool') not in ('subagent', 'send_message') or not target:
            raise ValueError('原成员的真实会话未知，不能复用')
        if routing is not None:
            raise ValueError('复用原会话不能同时换模型')
        args = dict(agent=target, message=call['args'].get('prompt') or call['args'].get('message', ''))
        result = dict(call, tool='send_message', args=args)
    else:
        attempt = int(failure.get('attempt', 0))
        agent = f'mc-{role}-recovery-{attempt}' if kind == 'subagent' else f'mc-{role}-retry-{attempt}'
        args = dict(call['args'])
        args.update(name=agent, description=f'{role}：接替原岗位缺失部分')
        result = dict(call, tool='subagent', args=args)
    key = 'message' if result['tool'] == 'send_message' else 'prompt'
    result['args'][key] += '\n[接替原岗位] 原任务已停止。保留已确认设计与有效成果，只补缺失部分；只写原岗位独占文件，不重做其他成员工作，不伪造原成员回执。'
    return result, stage


def prepare(out, role, kind='subagent', *, routing=None, models=None, reuse=False):
    out, plan, state = _data(out)
    members = _members(plan)
    if role not in members:
        raise ValueError('只能接管清单内的岗位')
    if role in state.get('transfers', {}) and not state['transfers'][role].get('completed'):
        raise ValueError('该岗位已有接管记录，不能重复创建')
    event = state.get('recovery', {}).get(role)
    if not event or not event.get('stopped'):
        raise ValueError('原任务停止尚未得到证实。请先记录实际失败或等待回执')
    stage = event.get('stage') or members[role]['stage']
    if _delivered(out, members[role], plan, stage):
        raise ValueError('已有有效成果，无需重复接管')
    if _broken(out, members[role], plan, stage):
        raise ValueError('该岗位文件已损坏，请先隔离保留再接管')
    if kind not in ('retry', 'subagent', 'lead'):
        raise ValueError('接管方式只能是 retry/subagent/lead')
    if kind == 'retry' and event['category'] not in ('transient', 'rate_limit', 'interrupted'):
        raise ValueError('额度、权限或参数错误不能盲目重试')
    if kind == 'retry' and routing is not None:
        raise ValueError('重试不能同时更换模型')
    if kind == 'retry' and event.get('nextAttempt') and _now() < datetime.datetime.fromisoformat(event['nextAttempt'].replace('Z', '+00:00')):
        raise ValueError('退避时间尚未结束，请稍后恢复')
    if kind == 'lead' and members[role]['kind'] in ('integrate', 'review'):
        raise ValueError('融合和独立验收不能由主管冒充。请选替补智能体或等待恢复')
    if kind == 'subagent' and event['category'] in ('exhausted', 'unavailable', 'permission') and routing is None:
        raise ValueError('该故障不能沿用原模型，请提供已授权的替代路由或选择主管接管')
    cfg = dict(plan['settings'])
    if kind == 'subagent' and routing is not None:
        if members[role]['job'] in (cfg.get('management') or {}).get('modelLocks', []):
            raise ValueError('该岗位模型已锁定，不能在接管时更换')
        cfg = routes.apply({**cfg, 'modelPolicy': 'auto',
                            'management': {**cfg.get('management', {}), 'autoModels': True}},
                           plan['settings']['team'], models, routing)
    call, stage = _call(out, plan, state, role, kind, routing=routing, reuse=reuse)
    if kind == 'subagent' and routing is not None:
        spec = routes.resolve(cfg, members[role]['job'], members[role].get('index', 0) + 1)
        if spec:
            call['args'].update(spec)
    if call['tool'] == 'subagent' and any(k in call['args'] for k in ('provider', 'model')):
        routes.validate_calls([call], models)
    transfer = dict(kind=kind, stage=stage, agent=call['args'].get('name'),
                    reuse=reuse, scope=scope(out, plan, members[role]),
                    route={k: call['args'][k] for k in ('provider', 'model') if k in call['args']},
                    dispatched=False, completed=False)
    rate = RATES[stage.removeprefix('fusion-')]
    proposal = dict(status='confirmation_required', role=role,
                    message='仅接替缺失部分，已交成果与预算记录保留。确认后才允许接管。',
                    file=_stage_path(out, members[role], stage).relative_to(out).as_posix(),
                    estimatedAdditionalReservation=rate)
    proposal.update(transfer)
    budget = plan['settings'].get('tokenBudget', 0)
    charged = max(state['spent'], state['reserved'])
    if budget and charged + rate > budget:
        raise ValueError('接管会超过项目 Token 预算，请先调整预算或暂停')
    proposal['digest'] = _digest(dict(plan=state['plan'], recovery=state.get('recovery', {}).get(role),
                                      lastCall=state.get('lastCalls', {}).get(role), **proposal))
    return proposal


def scope(out, plan, member):
    if member['kind'] != 'build':
        return []
    import studio_zones as zones
    return zones.scopes(out, plan).get(member['role'], [])


def activate(out, role, digest=None, *, confirmed=False, kind='subagent', routing=None, models=None, reuse=False):
    out, plan, state = _data(out)
    proposal = prepare(out, role, kind, routing=routing, models=models, reuse=reuse)
    if confirmed is not True:
        return proposal
    if digest != proposal['digest']:
        raise ValueError('接管提案已变化，请重新核对摘要')
    state.setdefault('transfers', {})[role] = {k: proposal[k] for k in
                               ('kind', 'stage', 'agent', 'scope', 'route', 'reuse', 'dispatched', 'completed')}
    state['transfers'][role]['digest'] = digest
    reservation = int(proposal['estimatedAdditionalReservation'])
    state.setdefault('reservations', {})[role] = reservation
    state['reserved'] = max(state['spent'], state['reserved']) + reservation
    state.setdefault('recoveryLog', []).append(dict(time=_iso(_now()), role=role,
                                                    action='authorize', kind=kind, digest=digest))
    _save(out, state)
    return dict(proposal, status='approved')


def outgoing(out, plan, state):
    for role, transfer in state.get('transfers', {}).items():
        if transfer.get('dispatched') or transfer.get('kind') == 'lead':
            continue
        stage = transfer.get('stage')
        if _delivered(out, _members(plan)[role], plan, stage):
            transfer['completed'] = True
            state['pending'] = [r for r in state['pending'] if r != role]
            continue
        call, stage = _call(out, plan, state, role, transfer['kind'], reuse=transfer.get('reuse', False))
        if call['tool'] == 'subagent' and transfer.get('route'):
            call['args'].update(transfer['route'])
        transfer.update(dispatched=True, stage=stage)
        budget = plan['settings'].get('tokenBudget', 0)
        if budget and max(state['spent'], state['reserved']) > budget:
            raise ValueError('补派会超过项目 Token 预算，已停止')
        if stage.startswith('fusion-'):
            import studio_fusion as panel
            phase = stage.removeprefix('fusion-')
            mgmt = panel._management(plan)
            scopes = set(mgmt['fusionScopes']) & set(panel.PHASE_SCOPES[phase])
            digest = panel._sources(out, plan, phase, scopes)
            record = state.setdefault('fusion', {}).setdefault(phase, {})
            record.update(source_sha256=digest, scopes=sorted(scopes), status='dispatch',
                          dispatched=True)
            in_flight = record.setdefault('inFlight', [])
            if role not in in_flight:
                in_flight.append(role)
        elif role not in state['pending']:
            state['pending'].append(role)
        fusion = state.setdefault('fusion', {}).setdefault('first', {})
        if role in fusion:
            fusion[role]['agent'] = transfer['agent']
            fusion[role]['model'] = dict(transfer.get('route', {}))
        if call['tool'] == 'subagent':
            state.setdefault('designAgents', {})[role] = transfer['agent']
        state.setdefault('lastCalls', {})[role] = call
        return dict(status='handoff', stage=stage, count=1, calls=[call], role=role,
                    reserved=state['reserved'], observed=state['spent'])
    return None


def complete_lead(out, role):
    out, plan, state = _data(out)
    transfer = state.get('transfers', {}).get(role)
    if not transfer or transfer.get('kind') != 'lead':
        raise ValueError('该岗位没有主管接管记录')
    member = _members(plan)[role]
    import studio_run as run
    if not run._ready(out, member, plan):
        raise ValueError('接管成果尚未生成或不符合原任务，请继续完成后再登记')
    transfer['completed'] = True
    state.setdefault('recoveryLog', []).append(dict(time=_iso(_now()), role=role, action='lead_completed'))
    _save(out, state)
    return dict(status='lead_completed', role=role, file=member['owned_files'][0])


def quarantine(out, role):
    out, plan, state = _data(out)
    member = _members(plan).get(role)
    if not member:
        raise ValueError('未知岗位')
    event = state.get('recovery', {}).get(role)
    if not event or not event.get('stopped') or not event.get('agentState'):
        raise ValueError('隔离前必须先记录原任务已停止及宿主状态')
    stage = event.get('stage') or member['stage']
    if _delivered(out, member, plan, stage):
        raise ValueError('有效成果不能隔离')
    path = _stage_path(out, member, stage)
    if not path.is_file():
        raise ValueError('未发现需要隔离的岗位文件')
    folder = out / '恢复隔离'
    if folder.is_symlink():
        raise ValueError('隔离目录不能是链接')
    folder.mkdir(exist_ok=True)
    target = folder / f"{_now().strftime('%Y%m%dT%H%M%S%fZ')}-{role}.json"
    if target.exists():
        raise ValueError('隔离文件已存在，请核对恢复目录')
    path.replace(target)
    event = dict(event, category='invalid', label=LABELS['invalid'], stage=stage,
                 isolated=target.relative_to(out).as_posix())
    state.setdefault('recovery', {})[role] = event
    state['pending'] = [r for r in state['pending'] if r != role]
    state.setdefault('transfers', {}).pop(role, None)
    reserved = state.get('reservations', {}).pop(role, 0)
    if reserved:
        state['reserved'] = max(state['spent'], state['reserved'] - reserved)
    state.setdefault('recoveryLog', []).append(dict(time=_iso(_now()), role=role, action='quarantine'))
    _save(out, state)
    return dict(status='quarantined', role=role, original=path.relative_to(out).as_posix(),
                preserved=target.relative_to(out).as_posix())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status', 'fail', 'unavailable', 'recovered', 'lead-all', 'retry',
                                           'takeover', 'complete-lead', 'quarantine'))
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--role')
    parser.add_argument('--kind', choices=(*KINDS, 'subagent', 'lead', 'retry'), default='unknown')
    parser.add_argument('--reason', default='')
    parser.add_argument('--stage')
    stopped = parser.add_mutually_exclusive_group()
    stopped.add_argument('--stopped', action='store_true')
    stopped.add_argument('--not-stopped', action='store_true')
    parser.add_argument('--agent-state', choices=AGENT_STATES)
    parser.add_argument('--confirmed', action='store_true')
    parser.add_argument('--expect')
    parser.add_argument('--routing', type=Path)
    parser.add_argument('--models', type=Path)
    parser.add_argument('--reuse', action='store_true')
    args = parser.parse_args(argv)
    try:
        role = args.role
        if args.action == 'status':
            result = status(args.out)
        elif args.action == 'fail':
            if args.kind not in KINDS:
                raise ValueError('故障类别无效')
            if not role or not args.reason:
                raise ValueError('请提供真实失败岗位和错误摘要，不读取密钥或原始响应')
            if args.stopped == args.not_stopped or not args.agent_state:
                raise ValueError('请明确 --stopped/--not-stopped，并提供 --agent-state')
            result = record(args.out, role, args.reason, category=args.kind,
                            stopped=args.stopped, agent_state=args.agent_state, stage=args.stage)
        elif args.action == 'unavailable':
            if not args.reason:
                raise ValueError('请提供真实不可用原因摘要，不保存原始响应')
            result = mark_unavailable(args.out, args.reason, agent_state=args.agent_state or 'unavailable')
        elif args.action == 'recovered':
            result = recovered(args.out)
        elif args.action == 'lead-all':
            result = activate_lead(args.out, args.expect, confirmed=args.confirmed)
        elif args.action == 'quarantine':
            result = quarantine(args.out, role)
        elif args.action == 'complete-lead':
            result = complete_lead(args.out, role)
        else:
            kind = 'retry' if args.action == 'retry' else args.kind
            if kind not in ('subagent', 'lead', 'retry'):
                raise ValueError('takeover 需指定 --kind subagent 或 lead')
            result = activate(args.out, role, args.expect, confirmed=args.confirmed,
                              kind=kind, routing=args.routing, models=args.models, reuse=args.reuse)
    except (OSError, ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError) as exc:
        print(str(exc)[:480], file=__import__('sys').stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
