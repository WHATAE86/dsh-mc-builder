"""Construction-first presets. Project seats and live concurrency are independent."""
import re

from studio_budget import STAGES, ROLE_KEYS, RATES, LEAD_ESTIMATE, normalize_team


# Same order as the 13 rows of the workshop. The lead is never a child seat.
TIERS = {
    'standard': (0,0,1,0, 2,0,1,1,0, 0,0,0,1),
    'premium':  (1,1,3,1, 3,1,2,2,1, 1,1,1,1),
    'master':   (2,2,5,3, 5,2,3,3,2, 1,1,1,2),
}
STAGE = {job:stage for stage,jobs in STAGES.items() for job in jobs}


def crew(team):
    return sum(team.get(k,0) for k in STAGES['build'])


def allocation(mode, settings):
    target = dict(zip(ROLE_KEYS,TIERS[mode],strict=True))
    allowed = dict(target)
    notes = []
    if not settings.get('research',True) and allowed['researchers']:
        allowed['researchers']=0
        notes.append('已关闭参考调研，不派调研师')
    review = settings.get('independentReview',True)
    if not review:
        for job in STAGES['review']: allowed[job]=0
        notes.append('独立验收已关闭，改为主管复核')
    cap=settings.get('maxAgents',6)
    limit=settings.get('projectLimit',30)
    budget=settings.get('tokenBudget',0)
    batch=settings.get('autoBatch',True)
    if type(cap) is not int or not 2<=cap<=8:
        raise ValueError('多人团队至少需要 2 个同时工作席位（含主管），请提高并发或选单人建造')
    if type(limit) is not int or not 1<=limit<=128 or type(budget) is not int or not 0<=budget<=100_000_000:
        raise ValueError('人数或 Token 预算无效')
    if type(batch) is not bool:raise ValueError('自动分批必须为开关')
    # Keep one designer, one full-scale builder, and the requested independent reviewer.
    core=['designers','builders']+(['reviewers'] if review else [])
    minimum=LEAD_ESTIMATE+sum(RATES[STAGE[job]] for job in core)
    if limit<len(core)+1 or budget and budget<minimum:
        raise ValueError(f'预算不足，保留设计、主体施工和已启用的验收至少需 {len(core)+1} 人、预估 {minimum} Token；请调整限额或改选单人建造')
    team=normalize_team({}); used=LEAD_ESTIMATE
    order=core+['interiors','landscape','builders','planners','designers','integrators',
                'roofers','decorators','structural','access','artistic','researchers']
    # Fill higher tiers round-robin, without overcommitting to redundant designers.
    order+=['builders','interiors','landscape','designers','roofers','decorators',
            'builders','interiors','landscape','builders','integrators','planners',
            'designers','integrators','researchers','reviewers','designers']
    cuts=set()
    for job in order:
        if team[job]>=allowed[job]:continue
        stage=STAGE[job]
        if job=='integrators' and team['designers']<2:continue
        if 1+sum(team.values())>=limit:
            cuts.add('项目人数上限');break
        if not batch and sum(team[j] for j in STAGES[stage])>=cap-1:
            cuts.add('关闭分批后的并发上限');continue
        if budget and used+RATES[stage]>budget:
            cuts.add('Token 预算');continue
        team[job]+=1
        used+=RATES[stage]
    if cuts:notes.append('、'.join(sorted(cuts))+f'：缩编为 {1+sum(team.values())} 人，施工 {crew(team)} 人')
    return team,notes


def shortages(plan, site=None):
    """Return blockers, not optional specialty hints. A role with zero staff stays at zero."""
    cfg=plan['settings']
    if cfg['mode']=='energy' or not cfg['subagents']:return []
    workers=plan.get('builders',[])
    jobs={m['job'] for m in workers}
    brief=plan['brief'].lower()
    # Explicit opt-outs should not make a brief such as ‘不需要内饰’ require interiors.
    brief=re.sub(r'(?:不需要|不做|不要|无需|无|不含|不建|不设|不用|取消|no |without )\s*(?:精细|完整|室内)?(?:内饰|室内装修|园林|景观|花园|interiors?|gardens?|landscaping)', '', brief)
    issues=[]
    if 'builders' not in jobs:issues.append('缺少主体施工，设计草稿不等于全尺寸施工')
    if 'interiors' not in jobs and re.search(r'内饰|室内(?:装|设计|陈设|布置|精装)|精装|interior|furnish',brief):
        issues.append('要求室内装修，未分配室内施工')
    zones=(site or {}).get('zones',[])
    if 'landscape' not in jobs and (any(z['kind']=='garden' for z in zones) or re.search(r'园林|花园|景观|庭园|绿化|landscap|garden',brief)):
        issues.append('要求园林景观，未分配园林施工')
    x,_,z=plan['size']
    large=(x*z>=65536 or sum(zone['kind']=='building' for zone in zones)>=3 or
           re.search(r'大型建筑群|多栋|多座建筑|大型城堡|大型城市|city district|large complex',brief))
    if large and len(workers)<2:issues.append('大型项目实际施工人员不足 2 人')
    if len([zone for zone in zones if zone['kind'] in ('building','garden','road','nature')])>1 and not (site or {}).get('assignments'):
        issues.append('多个施工区域没有分区负责人')
    return issues


CHOICES=['主管重新推荐完整施工团队','在现有预算和人数内重新分配','保留配置，明确由主管承担缺岗','返回修改设置或暂停']
