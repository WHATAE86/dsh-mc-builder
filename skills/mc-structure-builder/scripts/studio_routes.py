"""Project-only model routing. Never call a provider or modify team/settings files."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from studio_budget import MAX_PROJECT, ROLE_KEYS, normalize_team
from studio_policy import normalize_management

POLICIES = ('default', 'manual', 'auto', 'quality', 'speed', 'economy')
_MODEL_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/@+-]{0,127}')
_FORBIDDEN = re.compile(r'secret|password|api[_-]?key|bearer|sk-|\.\.', re.I)
_SEATS = frozenset(str(i) for i in range(1, MAX_PROJECT))


def _pair(raw):
    if not isinstance(raw, dict) or set(raw) != {'provider', 'model'}:
        raise ValueError('模型字段仅支持 provider 与 model，不能携带凭据、URL 或命令')
    for value in raw.values():
        if not isinstance(value, str) or not _MODEL_ID.fullmatch(value) or _FORBIDDEN.search(value):
            raise ValueError('模型标识无效，不能包含凭据、URL 或命令')
    return dict(provider=raw['provider'], model=raw['model'])


def _roles(raw):
    if not isinstance(raw, dict) or set(raw).difference(ROLE_KEYS):
        raise ValueError('模型配置无效：应为已知岗位到模型的映射')
    return raw.items()


def normalize_roles(raw):
    return {job: _pair(spec) for job, spec in _roles(raw)}


def normalize_seats(raw):
    """Only canonical, one-based JSON keys; presets need not match today's team."""
    clean = {}
    for job, seats in _roles(raw):
        if not isinstance(seats, dict) or set(seats).difference(_SEATS):
            raise ValueError(f'seatModels[{job}] 席位编号必须是 1–{MAX_PROJECT - 1} 的十进制字符串')
        if seats:
            clean[job] = {key: _pair(spec) for key, spec in seats.items()}
    return clean


def _policy(cfg):
    if 'modelPolicy' not in cfg:
        return 'legacy'  # v1.6: explicit role settings still apply.
    if cfg['modelPolicy'] not in POLICIES:
        raise ValueError('未知模型策略 modelPolicy')
    return cfg['modelPolicy']


def _lookup(roles, seats, job, index):
    return seats.get(job, {}).get(str(index), roles.get(job, {}))


def resolve(cfg, job, index):
    """Resolve one spawn, not an authorization check. The lead always follows DSH."""
    if job not in ROLE_KEYS or type(index) is not int or not 1 <= index < MAX_PROJECT:
        raise ValueError('岗位或席位编号无效，席位从 1 开始')
    if _policy(cfg) == 'default':
        return {}
    roles = normalize_roles(cfg.get('roleModels', {}))
    seats = normalize_seats(cfg.get('seatModels', {}))
    return _lookup(roles, seats, job, index)


def _read(value):
    if isinstance(value, (str, Path)):
        return json.loads(Path(value).read_text(encoding='utf-8-sig'))
    return value


def _catalog(models):
    """Only the raw mc_studio(action='models') grant snapshot, never routing data."""
    if models is None:
        return {}
    data = _read(models)
    if (not isinstance(data, dict) or type(data.get('available')) is not bool
            or not isinstance(data.get('models'), list)):
        raise ValueError('--models 须为 mc_studio 返回的 {available, models:[...]}')
    if not data['available']:
        return {}
    catalog = {}
    for row in data['models']:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ('provider', 'model')):
            raise ValueError('--models 含无效的授权记录')
        key = row['provider'], row['model']
        if key in catalog:
            raise ValueError('--models 含重复的授权记录')
        catalog[key] = row.get('label')
    return catalog


def _authorize(spec, catalog):
    if not catalog:
        raise ValueError('显式指定模型需要当前可用的 --models 授权清单')
    if (spec['provider'], spec['model']) not in catalog:
        raise ValueError('指定模型未授权，请重新选择或跟随 DSH')


def validate_calls(calls, models=None):
    """Re-check only new explicit spawns immediately before committing a batch."""
    catalog = None
    for call in calls:
        if call.get('tool') != 'subagent':
            continue
        args = call['args']
        route = {key: args[key] for key in ('provider', 'model') if key in args}
        if route:
            spec = _pair(route)
            if catalog is None:
                catalog = _catalog(models)
            _authorize(spec, catalog)


# WorkBuddy uses “Name · x0.11”. A model name like “Fast-4x” is not evidence.
_RATE = re.compile(r'(?:· *[xX×] *([0-9]{1,8}(?:\.[0-9]{1,8})?)|'
                   r'([\[(（]) *([0-9]{1,8}(?:\.[0-9]{1,8})?) *[xX×] *([\])）]))$')


def _economy(catalog):
    """Require one provider, explicit rates for *every* model and a unique minimum."""
    if len(catalog) < 2 or len({provider for provider, _ in catalog}) != 1:
        return None
    rates = {}
    for key, label in catalog.items():
        match = _RATE.search(label.strip()) if isinstance(label, str) else None
        if not match or (match[2] and {'(': ')', '[': ']', '（': '）'}[match[2]] != match[4]):
            return None
        rates[key] = Decimal(match[1] or match[3])
    best = min(rates, key=rates.get)
    if list(rates.values()).count(rates[best]) != 1:
        return None
    return _pair(dict(provider=best[0], model=best[1])), rates[best]


def _merge(raw, team, roles, seats, locks):
    if not isinstance(raw, dict) or set(raw) - {'reason', 'roleModels', 'seatModels'}:
        raise ValueError('--routing 仅允许 reason、roleModels、seatModels，不能修改人数或策略')
    reason = raw.get('reason')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 600:
        raise ValueError('--routing 必须提供 1–600 字的模型选择依据 reason')
    proposed = normalize_roles(raw.get('roleModels', {}))
    overrides = normalize_seats(raw.get('seatModels', {}))
    if not proposed and not overrides:
        raise ValueError('--routing 未提供岗位或席位模型建议')
    for job, spec in proposed.items():
        if not team[job]:
            raise ValueError(f'当前团队未设置 {job} 岗位')
        if job in locks and roles.get(job) != spec:
            raise ValueError(f'{job} 岗位模型已锁定')
        roles[job] = spec
    for job, patch in overrides.items():
        current = seats.setdefault(job, {})
        for key, spec in patch.items():
            if int(key) > team[job]:
                raise ValueError(f'{job} 席位超出当前团队人数')
            if (job in locks or key in current) and current.get(key) != spec:
                raise ValueError(f'{job} 第 {key} 席模型已锁定或由用户指定')
            current[key] = spec
    return reason.strip()


def _summary(team, roles, seats):
    counts = Counter()
    for job, count in team.items():
        for i in range(1, count + 1):
            spec = _lookup(roles, seats, job, i)
            if spec:
                counts[spec['provider'], spec['model']] += 1
    total, explicit = sum(team.values()), sum(counts.values())
    return dict(total=total, explicit=explicit, follow=total - explicit,
                byModel=[dict(provider=p, model=m, count=n) for (p, m), n in counts.items()])


def recommend(cfg, team, models=None, routing=None):
    """Preview effective routes for a fixed roster; both inputs accept JSON objects or paths."""
    team = normalize_team(team)
    policy = _policy(cfg)
    mgmt = normalize_management(cfg.get('management'))
    locks = mgmt['modelLocks']
    automatic = policy in ('auto', 'quality', 'speed', 'economy') and mgmt['autoModels']
    if routing is not None and not automatic:
        raise ValueError('当前模型策略或 autoModels=false 不允许主管提交 --routing')

    if policy == 'default':
        roles, seats = {}, {}
        reason = '所有席位跟随 DSH，忽略已保存的指定模型。'
    else:
        roles = normalize_roles(cfg.get('roleModels', {}))
        seats = normalize_seats(cfg.get('seatModels', {}))
        catalog = _catalog(models)
        reason = '保留指定模型，其余席位跟随 DSH。'
        if routing is not None:
            reason = _merge(_read(routing), team, roles, seats, locks)
        elif automatic:
            reason = '无充分可比数据。主管可提交带依据的 --routing；未指定的席位跟随 DSH。'
            choice = _economy(catalog) if policy == 'economy' else None
            if choice:
                spec, rate = choice
                for job, count in team.items():
                    if job in locks or job in roles:
                        continue
                    if any(str(i) not in seats.get(job, {}) for i in range(1, count + 1)):
                        roles[job] = dict(spec)
                reason = f'同一提供方的授权清单中最低标注倍率为 {rate}x，仅补齐未锁定且未指定的席位，不代表实际账单。'
        for spec in roles.values():
            _authorize(spec, catalog)
        for mapping in seats.values():
            for spec in mapping.values():
                _authorize(spec, catalog)
    return dict(modelPolicy=policy, roleModels=roles, seatModels=seats,
                summary=_summary(team, roles, seats), reason=reason)


def apply(cfg, team, models=None, routing=None):
    """Return a project copy; never write recommendations back to the user's preset."""
    report = recommend(cfg, team, models, routing)
    return {**cfg, 'roleModels': report.pop('roleModels'), 'seatModels': report.pop('seatModels'),
            'modelRouting': report}
