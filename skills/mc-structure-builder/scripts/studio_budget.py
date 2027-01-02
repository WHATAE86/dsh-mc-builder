"""Shared, deterministic capacity and *planning* estimates, not provider prices."""
from __future__ import annotations

STAGES = {
    'prepare': ('planners','researchers'),
    'design': ('designers',),
    'integrate': ('integrators',),
    'build': ('builders','roofers','interiors','landscape','decorators'),
    'review': ('structural','artistic','access','reviewers'),
}
ROLE_KEYS = tuple(job for roles in STAGES.values() for job in roles)
LEGACY = ('planners','designers','integrators','reviewers')
MAX_PROJECT = 128
MAX_CONCURRENT = MAX_PROJECT
PARALLEL = {'save':5, 'balanced':9, 'fast':17, 'host':MAX_PROJECT}
LEAD_ESTIMATE = 6000
RATES = {'prepare': 2500, 'design': 8000, 'integrate': 4000, 'build': 6000, 'review': 3500}


def _number(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name}需要 {low}–{high} 的整数')
    return value


def parallel_limit(settings):
    """The effective launch cap includes the lead. The live tree can only lower this."""
    mode=settings.get('parallelMode','custom')
    if mode=='custom':return _number(settings.get('maxAgents',8),1,MAX_CONCURRENT,'同时工作人数')
    if mode not in PARALLEL:raise ValueError('未知并行策略')
    return PARALLEL[mode]


def normalize_team(team):
    if not isinstance(team,dict) or set(team)-set(ROLE_KEYS):
        raise ValueError('自定义团队包含未知岗位')
    return {job:_number(team.get(job,0),0,MAX_PROJECT-1,job) for job in ROLE_KEYS}


def stage_sizes(team):
    return {stage:sum(team[job] for job in roles) for stage,roles in STAGES.items()}


def automatic_team(settings):
    """Conservative fallback for a blank plan. An explicit all-zero team is solo."""
    team=normalize_team({})
    cap=min(settings.get('projectLimit',30),parallel_limit({'maxAgents':6,**settings}))
    if cap<=1: return team
    team['designers']=1
    remaining=cap-2
    if remaining:
        team['builders']=1
        remaining-=1
    if remaining and settings.get('independentReview',True):
        team['reviewers']=1
        remaining-=1
    desired=_number(settings.get('variants',3),1,4,'默认设计稿')
    if remaining>=2 and desired>=2:
        team['integrators']=1
        remaining-=1
    extra=min(remaining,desired-1)
    team['designers']+=extra
    if remaining>extra: team['planners']=1
    return team


def validate_allocation(team, settings):
    team = normalize_team(team)
    seats = parallel_limit(settings)
    limit = _number(settings.get('projectLimit',seats),1,MAX_PROJECT,'项目总人数')
    _number(settings.get('tokenBudget',0),0,100_000_000,'Token 预算')
    batch = settings.get('autoBatch',True)
    if type(batch) is not bool: raise ValueError('自动分批必须为开关')
    total = 1 + sum(team.values())
    if total > limit: raise ValueError(f'含主管共 {total} 人，超过上限 {limit}，请减少人数或提高项目总人数预算')
    if total > 1 and seats < 2: raise ValueError('有子任务时，同时工作人数至少为 2（含主管）')
    if total > 1 and not team['designers']: raise ValueError('团队至少需要 1 名方案设计师')
    if team['integrators'] and team['designers'] < 2:
        from studio_policy import normalize_management, phase_jobs
        m=normalize_management(settings.get('management'))
        if not any(phase_jobs(team,m,phase) for phase in ('prepare','build','review') if phase in m.get('fusionPhases',('prepare','build','review'))):
            raise ValueError('仅融合设计时至少需要 2 份方案；也可让融合师负责其他有成果的阶段')
    if not batch and max(stage_sizes(team).values()) >= seats:
        raise ValueError('单个阶段人数超过可用并发，请开启自动分批或减少该阶段人数')
    return total


def summary(team, settings):
    roles=normalize_team(team)
    validate_allocation(roles,settings)
    slots=max(1,parallel_limit(settings)-1)
    sizes=stage_sizes(roles)
    estimate=LEAD_ESTIMATE+sum(n*RATES[s] for s,n in sizes.items())
    budget=settings.get('tokenBudget',0)
    cost='low' if estimate<=12000 else 'medium' if estimate<=35000 else 'high' if estimate<=80000 else 'veryHigh'
    batches={s:(n+slots-1)//slots for s,n in sizes.items()}
    return dict(batchCount=sum(batches.values()),stageBatches=batches,peak=1+min(slots,max(sizes.values())),
                tokenEstimate=estimate,cost=cost,budgetExceeded=bool(budget and estimate>budget))
