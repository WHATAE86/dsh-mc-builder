"""取批观察时钟：只统计已核对的产出，不把宿主在线人数或预留额度当作进度。

status --out DIR [--allow-history --history DIR DIR DIR ...] 只读，不查找历史目录。
时间是首次取批至观察/验收的墙钟，含离线和轮询间隔，不是模型运行秒数。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time


PLAN = '任务清单.json'
STATE = '派发进度.json'
MIN_SAMPLES = 3
INVALID = (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError)


def _now(clock):
    # A backwards system clock must not subtract elapsed time or yield ETA samples.
    now = time.time()
    if now < clock.get('last', now):
        clock['partial'] = True
        return clock['last']
    return now


def _selection(clock, now):
    return clock.get('wait', 0) + now - clock.get('selecting', now)


def selected(state):
    """Close the observed manual choice interval, e.g. when a new round is requested."""
    clock = state.get('timing') or {}
    if 'selecting' in clock:
        clock['last'] = _now(clock)
        clock['wait'] = _selection(clock, clock['last'])
        del clock['selecting']


def _progress(plan, state, verified):
    """Count assignments, not identities: a shared panel can submit at multiple stages."""
    stages = {m['role']: m['stage'] for group in ('roles', 'builders', 'integrators', 'reviewers')
              for m in plan.get(group, [])}
    if 'design' not in plan['settings'].get('fusionPhases', ['design']):
        stages = {role: stage for role, stage in stages.items() if stage != 'integrate'}
    total = set(stages)
    done = total.intersection(verified)
    flying = total.intersection(state.get('pending', ())) - done
    # Optional, conflict-triggered checkpoints count only when actually opened.
    panel = {m['role'] for m in plan.get('integrators', [])}
    for phase in ('prepare', 'build', 'review'):
        item = state.get('fusion', {}).get(phase, {})
        if not item.get('dispatched'):
            continue
        prefix = f'fusion-{phase}:'
        pending = panel.intersection(item.get('pending', ()))
        if item.get('status') == 'fused':
            votes = panel.intersection(item['decision']['votes'])
            pending = set()
        else:
            votes = panel - pending
        total.update(prefix + r for r in votes | pending)
        done.update(prefix + r for r in votes)
        flying.update(prefix + r for r in pending.intersection(item.get('inFlight', ())))
    return total, done, flying


def _summary(plan, state, now):
    clock = state.get('timing', {})
    verified = set(clock.get('verified', ()))
    current = state.get('designRound', {})
    if current.get('number') != clock.get('round'):
        # Between switching rounds and the next verification, even restored files are unverified.
        verified.difference_update(current.get('targets', ()))
        verified.difference_update(m['role'] for m in plan.get('integrators', []))
    total, done, flying = _progress(plan, state, verified)
    end = clock.get('finished', now)
    timed = 'start' in clock
    return dict(status=clock.get('status'), stage=clock.get('stage'),
                wallSeconds=round(end - clock['start'], 3) if timed else None,
                selectionSeconds=round(_selection(clock, end), 3) if timed else None,
                partial=clock.get('partial', not timed), awaitingSelection='selecting' in clock,
                completed=len(done), inFlight=len(flying), queued=len(total - done - flying),
                total=len(total), waves=state.get('waves', 0), running=clock.get('running'), limit=clock.get('limit'),
                observed=state.get('spent'), reserved=state.get('reserved'), budget=plan['settings'].get('tokenBudget'),
                etaSeconds=None, samples=0)


def record(out, plan, state, result, running, limit):
    """Inside the dispatch lock, immediately before saving state. No file writes here."""
    verified = result.pop('_completed', None)
    clock = state.setdefault('timing', {})
    now = _now(clock)
    status, stage = result['status'], result.get('stage')
    if 'start' not in clock:
        prior = state.get('waves', 0) > int(status == 'dispatch') or bool(verified)
        clock.update(start=now, partial=prior, plan=state.get('plan'), batches=[], points=[])
    if 'finished' in clock and status == 'review' and clock.get('plan') == state.get('plan'):
        return _summary(plan, state, now)
    if clock.get('plan') != state.get('plan') or 'finished' in clock:
        clock['partial'] = True
        clock.pop('finished', None)
        clock.pop('evidence', None)
    waiting = result.get('awaitingSelection', status == 'fuse' and plan['settings'].get('selection') == 'manual')
    if waiting:
        clock.setdefault('selecting', now)
    elif 'selecting' in clock:
        clock['wait'] = _selection(clock, now)
        del clock['selecting']
    current = state.get('designRound', {})
    if verified is not None:
        verified = set(verified)
        if status == 'waiting' and not stage and current.get('number') == clock.get('round'):
            # Fast-path polling verifies only pending roles. Preserve earlier observations
            # unless that output has been removed or sent back for another attempt.
            from studio_run import _file
            prior = set(clock.get('verified', ())) - set(state.get('pending', ()))
            for group in ('roles', 'builders', 'integrators', 'reviewers'):
                for member in plan.get(group, []):
                    if member['role'] in prior and _file(out, member).is_file():
                        verified.add(member['role'])
        clock['verified'] = sorted(verified)
    clock['round'] = current.get('number')
    clock.update(last=now, running=running, limit=limit, status=status, stage=stage)
    total, done, flying = _progress(plan, state, clock.get('verified', ()))
    prefix = stage + ':' if stage and stage.startswith('fusion-') else ''
    calls = [prefix + c['role'] for c in result.get('calls', ())]
    for batch in clock['batches']:
        if 'end' in batch or batch.get('interrupted'):
            continue
        roles = set(batch['roles'])
        if roles <= done:
            batch['end'] = now  # upper bound: first observation, not worker CPU time
        elif roles.intersection(calls) or not roles <= done | flying:
            batch['interrupted'] = True
            clock['partial'] = True
    if status in ('dispatch', 'handoff') and calls:
        clock['batches'].append(dict(wave=state['waves'], stage=stage, start=now, roles=calls))
    # Collapse identical polls. Compare only the same observed handoff, never weighted %.
    key = [status, stage, state.get('waves', 0), len(total), len(done), len(flying), limit, clock['round']]
    points = clock['points']
    if not points or points[-1]['key'] != key:
        points.append(dict(key=key, elapsed=now - clock['start'] - _selection(clock, now)))
    return _summary(plan, state, now)


def _read(out, name):
    path = out / name
    if path.resolve() != path or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError('无效的项目记录：' + name)
    return path.read_bytes()


def _load(out):
    raw = _read(out, PLAN)
    plan = json.loads(raw)
    state = json.loads(_read(out, STATE)) if (out / STATE).exists() else {}
    if state and state.get('plan') != hashlib.sha256(raw).hexdigest():
        raise ValueError('派发进度与任务清单不一致')
    return plan, state


def finish(project, info):
    """Call only after publishing the acceptance record. Never alter the verdict or audit."""
    if not project or info.get('verdict') not in ('pass', 'pause', 'rework'):
        return None
    out = Path(project).resolve()
    lock = out / '.studio-dispatch.lock'
    try:
        lock.touch(exist_ok=False)
        try:
            plan, state = _load(out)
            clock = state.get('timing')
            if not clock or 'start' not in clock:
                return None
            if clock.get('evidence') == info['evidence']:
                return _summary(plan, state, clock['last'])
            selected(state)
            now = _now(clock)
            clock.update(last=now, status=info['verdict'], stage='finish', evidence=info['evidence'])
            clock.pop('finished', None)
            if info.get('ok') is True and info['verdict'] == 'pass':
                clock['finished'] = now
            from studio_run import _save
            _save(out / STATE, state)
            return _summary(plan, state, now)
        finally:
            lock.unlink(missing_ok=True)
    except INVALID:
        return None  # optional telemetry must not turn an accepted delivery into a failure


def _sample(out, plan, key):
    other, state = _load(out)
    clock = state['timing']
    if (clock.get('partial', True) or clock.get('status') != 'pass' or clock['plan'] != state['plan']
            or any(other[k] != plan[k] for k in ('size', 'data_version', 'settings'))
            or not clock['batches'] or any('end' not in b for b in clock['batches'])):
        return None
    audit = json.loads(_read(out, '验收/验收.json'))
    if (audit.get('ok') is not True or audit.get('verdict') != 'pass' or not audit.get('evidence')
            or audit['evidence'] != clock['evidence']):
        return None
    duration = clock['finished'] - clock['start'] - clock.get('wait', 0)
    matches = [p['elapsed'] for p in clock['points'] if p['key'] == key]
    if len(matches) == 1 and 0 <= matches[0] < duration and math.isfinite(duration):
        return audit['evidence'], duration - matches[0]


def status(out, *, history=(), allow_history=False):
    """Read only explicitly approved examples, deduplicated by acceptance evidence."""
    if history and not allow_history:
        raise ValueError('比较历史项目需要先获得用户许可，再指定 --allow-history')
    out = Path(out).resolve()
    plan, state = _load(out)
    clock = state.get('timing', {})
    now = _now(clock)
    summary = _summary(plan, state, now)
    if (not history or summary['partial'] or summary['awaitingSelection'] or not clock.get('points')
            or clock.get('round') != state.get('designRound', {}).get('number')
            or clock.get('status') not in ('dispatch', 'waiting', 'preview', 'assemble', 'deliver', 'review', 'fuse')):
        return summary
    point = clock['points'][-1]
    samples = {}
    for folder in history:
        try:
            folder = Path(folder).resolve()
            sample = _sample(folder, plan, point['key']) if folder != out else None
            if sample:
                samples[sample[0]] = sample[1]
        except INVALID:
            continue  # invalid, incomplete or pre-clock project: no inferred timestamps
    summary['samples'] = len(samples)
    since = now - clock['start'] - _selection(clock, now) - point['elapsed']
    if len(samples) >= MIN_SAMPLES and 0 <= since < max(samples.values()):
        summary['etaSeconds'] = math.ceil(max(samples.values()) - since)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['status'])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--history', nargs='+', action='extend', default=[], type=Path)
    parser.add_argument('--allow-history', action='store_true', help='仅在用户许可比较这些项目后指定')
    args = parser.parse_args(argv)
    try:
        result = status(args.out, history=args.history, allow_history=args.allow_history)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    except INVALID as exc:
        parser.error(str(exc)[:240])


if __name__ == '__main__':
    main()
