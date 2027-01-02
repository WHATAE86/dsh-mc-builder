"""Management policy and the shared panel's conservative workload estimate."""
from copy import deepcopy
from studio_budget import STAGES, ROLE_KEYS, RATES, normalize_team, summary, parallel_limit

SCOPES=(*STAGES['prepare'],'designers',*STAGES['build'],'review')
PHASES=('prepare','design','build','review')
DEFAULT_MANAGEMENT=dict(mode='manual',countLocks=[],modelLocks=[],autoModels=True,
                        dynamic=False,addRoles=False,askBudget=True,showPlan=True,
                        fusionMode='auto',fusionScopes=['designers'],reusePanel=True,
                        keepDecisions=True,askConflict=True,collaboration={})


def normalize_management(raw=None):
    if raw is None: raw={}
    if not isinstance(raw,dict) or set(raw)-DEFAULT_MANAGEMENT.keys()-{'fusionPhases'}:
        raise ValueError('未知团队管理设置')
    m=deepcopy(DEFAULT_MANAGEMENT);m.update(deepcopy(raw))
    for key,default in DEFAULT_MANAGEMENT.items():
        if type(m[key]) is not type(default):raise ValueError('管理设置类型无效：'+key)
    if m['mode'] not in ('manual','auto','assisted') or m['fusionMode'] not in ('always','auto','conflicts'):
        raise ValueError('未知组队或融合方式')
    for key,available in [('countLocks',ROLE_KEYS),('modelLocks',ROLE_KEYS),('fusionScopes',SCOPES),('fusionPhases',PHASES)]:
        if key not in m:continue
        values=m[key]
        if not isinstance(values,list) or any(v not in available for v in values) or len(set(values))!=len(values):
            raise ValueError('岗位或阶段选择无效：'+key)
    if 'fusionPhases' in m and m['fusionMode']!='auto':raise ValueError('仅 AI 判断模式可选择参与阶段')
    for job,kind in m['collaboration'].items():
        if job not in SCOPES[:-1] or kind not in ('split','compete','hybrid'):
            raise ValueError('未知岗位协作方式')
    if m['mode']=='assisted':m['showPlan']=True
    return m


def phase_jobs(team, management, phase):
    scopes=management['fusionScopes']
    return [k for k in STAGES[phase] if team[k] and ('review' if phase=='review' else k) in scopes]


def management_summary(team,settings):
    """Reuse saves identities, not model calls. Estimate every eligible stage."""
    m=normalize_management(settings.get('management'))
    team=normalize_team(team); n=team['integrators']
    phases=[]
    for phase in PHASES:
        if not n or phase not in m.get('fusionPhases', PHASES):continue
        if not phase_jobs(team,m,phase) or (phase=='design' and team['designers']<2):continue
        phases.append(phase)
    if n and not phases: raise ValueError('融合师没有可处理的阶段，请勾选有成果的范围或将融合人数设为 0')
    for job,kind in m['collaboration'].items():
        if job in STAGES['build'] and kind=='compete' and team[job]>1 and n and (job not in m['fusionScopes'] or 'build' not in phases):
            raise ValueError('竞争施工需要勾选对应融合范围，并让融合师参与施工阶段')
    stats=summary(team,{**settings,'management':m})
    repeats=max(0,len(phases)-1)
    extra=0 if m['reusePanel'] else repeats*n
    total=1+sum(team.values())+extra
    if total>settings.get('projectLimit',settings.get('maxAgents',8)):
        raise ValueError(f'每阶段新建融合团队后需要 {total} 人，超过项目上限；请复用融合师或提高人数预算')
    slots=max(1,parallel_limit(settings)-1)
    waves=(n+slots-1)//slots
    stats['stageBatches']['integrate']=waves if 'design' in phases else 0
    for phase in phases:
        if phase!='design':stats['stageBatches'][phase]+=waves
    tokens=stats['tokenEstimate']+repeats*n*RATES['integrate']
    stats.update(extraSeats=extra,fusionPhases=phases,fusionCalls=len(phases)*n,
                 batchCount=sum(stats['stageBatches'].values()),tokenEstimate=tokens,
                 cost='low' if tokens<=12000 else 'medium' if tokens<=35000 else 'high' if tokens<=80000 else 'veryHigh',
                 budgetExceeded=bool(settings.get('tokenBudget') and tokens>settings['tokenBudget']))
    return stats
