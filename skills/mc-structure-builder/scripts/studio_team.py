#!/usr/bin/env python3
"""轻量化并行方案协议（本地 CLI，主控为 DSH Agent）。

职责边界：
  * 主控（DSH Agent）启用 subagent/send_message/list_agents，按 `派发指令.json` 的
    design → integrate → review 阶段依次派发；调用后自然结束当轮等待返回，不轮询。
  * 本 CLI 只做本地确定性工作流：模式/人数/预算、角色独立文件、统一机位预览、
    约束检查、融合与评审记录；绝不调用 LLM、不执行角色脚本、不联网。
  * 人数含主管、融合角色、独立评审角色；energy=1 人不产生任何子智能体。
  * 最终成品只使用 0.8+ deliver.py / review_gate.py 验收；单人模式始终可用。
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from studio_budget import (ROLE_KEYS as JOB_KEYS, STAGES as BUDGET_STAGES, parallel_limit, MAX_CONCURRENT,
                           automatic_team, normalize_team, validate_allocation, summary)
from studio_policy import normalize_management, management_summary
import studio_tiers as tiers
import studio_routes as routes

SCHEMA_PLAN = "mc-studio/plan/1"
SCHEMA_PROPOSAL = "mc-studio/proposal/1"
SCHEMA_INTEGRATOR = "mc-studio/integrator/1"
SCHEMA_OPINION = "mc-studio/independent-opinion/1"
SCHEMA_FUSION = "mc-studio/fusion/1"
SCHEMA_REVIEW = "mc-studio/review/1"

MAX_HEADCOUNT = 8          # Only for the archived four-role workflow and the legacy demo.
MAX_VOLUME = 64_000_000    # X*Y*Z 体素上限，防止 OOM
MAX_BLOCKS = 200_000       # 单份设计数据 JSON 坐标上限
MAX_FUSED_BLOCKS = 300_000
NATIVE_TOOLS = ["subagent", "send_message", "list_agents"]
EXTENDED_STAGES = ("prepare", "design", "integrate", "build", "review")
RUN_KEYS = ('parallelMode','modelPolicy','seatModels','scheduling','draftQuality','modelRouting')
EXT_SETTING_KEYS = ("projectLimit", "autoBatch", "tokenBudget", "roleModels", "management", *RUN_KEYS)

# Legacy draft-only defaults for old fixtures and the offline demo. New teams use tiers.
MODES: dict[str, dict[str, Any]] = {
    "energy": dict(headcount=1, drafts=0, short=False, fuse_role=False,
                   independent_review=False, retries=0, research=False, extract=False,
                   split=False, memory=False, max_ms=120000, max_tokens=12000),
    "standard": dict(headcount=3, drafts=1, short=False, fuse_role=False,
                     independent_review=True, retries=1, research=True, extract=False,
                     split=True, memory=True, max_ms=240000, max_tokens=32000),
    "premium": dict(headcount=6, drafts=2, short=True, fuse_role=True,
                    independent_review=True, retries=1, research=True, extract=True,
                    split=True, memory=True, max_ms=420000, max_tokens=64000),
    "master": dict(headcount=8, drafts=4, short=True, fuse_role=True,
                   independent_review=True, retries=2, research=True, extract=True,
                   split=True, memory=True, max_ms=600000, max_tokens=120000),
}
REUSES = ("mixed", "reuse", "original", "specified")
SELECTIONS = ("auto", "manual")

SHORT_SPEC = dict(role="planner", kind="short", slot="constraints",
                  direction="场地与约束核查",
                  task="核查版本、尺寸、禁建区、步行线、入口与目标点，输出约束清单与统一机位；不写几何。")
DRAFT_SPECS = [
    dict(role="architect", kind="draft", slot="main_hall", direction="主楼体量与屋顶",
         task="给出主楼体量与屋顶方向，写成设计数据 JSON（含 blocks 与 0.8 plan 片段）。"),
    dict(role="facade", kind="draft", slot="facade", direction="立面入口与采光",
         task="给出立面、入口、拱窗与采光方向，写成设计数据 JSON（含 blocks 与 0.8 plan 片段）。"),
    dict(role="interior", kind="draft", slot="interior", direction="动线楼梯与室内",
         task="给出楼梯、动线、室内节点与灯具方向，写成设计数据 JSON（含 blocks 与 0.8 plan 片段）。"),
    dict(role="landscape", kind="draft", slot="landscape", direction="庭院与景观照明",
         task="给出庭院、铺装与景观照明方向，写成设计数据 JSON（含 blocks 与 0.8 plan 片段）。"),
]
INTEGRATOR_SPEC = dict(role="integrator", agent="mc-integrator", kind="integrate",
                       owned_files=["融合/融合意见.json"], opinion_file="融合/融合意见.json")
REVIEWER_SPEC = dict(role="reviewer", agent="mc-reviewer", kind="review",
                      owned_files=["评审/独立意见.json"], opinion_file="评审/独立意见.json")

# 13 个岗位的阶段、种类与白话职责（扩展自定义团队使用）
JOB_SPECS: dict[str, dict[str, Any]] = {
    'planners': dict(stage='prepare', kind='short', label='场地规划', slot='constraints',
                     direction='场地与约束核查',
                     task='核查版本、尺寸、禁建区、步行线、入口与目标点，输出约束清单与统一机位；不写几何。'),
    'researchers': dict(stage='prepare', kind='short', label='建筑参考调研', slot='research',
                        direction='建筑参考与风格调研',
                        task='调研与需求相符的建筑体量、屋顶、材质与采光参考，输出约束清单与风格建议；不写几何。'),
    'designers': dict(stage='design', kind='draft', label='方案设计', slot='main_hall',
                      direction='整体建筑方案',
                      task='给出完整建筑方案，写成设计数据 JSON（必须含 blocks 非空气格与 0.8 plan 片段）。'),
    'integrators': dict(stage='integrate', kind='integrate', label='独立融合', slot='fusion',
                        direction='独立融合择优',
                        task='读取同机位对比、约束检查与所有设计稿，选择整体(whole)或按部件(parts)融合。'),
    'builders': dict(stage='build', kind='build', label='主体建筑', slot='body',
                     direction='主体结构与墙体',
                     task='按融合方案增量补建主体墙、地基与楼层，只写独占施工 JSON。'),
    'roofers': dict(stage='build', kind='build', label='屋顶设计', slot='roof',
                    direction='屋顶与檐口',
                    task='按融合方案增量补建屋顶、屋脊与檐口，只写独占施工 JSON。'),
    'interiors': dict(stage='build', kind='build', label='室内设计', slot='interior',
                      direction='室内楼梯与动线',
                      task='按融合方案增量补建楼梯、室内隔断与灯具，只写独占施工 JSON。'),
    'landscape': dict(stage='build', kind='build', label='园林景观', slot='landscape',
                      direction='庭院与景观',
                      task='按融合方案增量补建庭院、铺装与景观照明，只写独占施工 JSON。'),
    'decorators': dict(stage='build', kind='build', label='细节装饰', slot='decor',
                       direction='立面与细节装饰',
                       task='按融合方案增量补建门窗、装饰与构件细节，只写独占施工 JSON。'),
    'structural': dict(stage='review', kind='review', label='结构合理性验收', slot='structural',
                       direction='结构合理性验收',
                       task='核对承重、接地、屋顶支撑、方块状态与 0.8+ 交付闸门证据。'),
    'artistic': dict(stage='review', kind='review', label='建筑艺术性验收', slot='artistic',
                     direction='建筑艺术性验收',
                     task='核对体量比例、屋顶轮廓、材质搭配与同机位预览的视觉效果。'),
    'access': dict(stage='review', kind='review', label='玩家通行验收', slot='access',
                   direction='玩家通行验收',
                   task='核对入口、楼梯净空、门洞与玩家可通行路径，报告阻塞与悬空。'),
    'reviewers': dict(stage='review', kind='review', label='用户需求符合度验收', slot='requirements',
                      direction='用户需求符合度验收',
                      task='核对需求覆盖、独立评审意见、闸门摘要与整体交付是否符合用户要求。'),
}

SEAT_FOCUSES: dict[str, tuple[str, ...]] = {
    'planners': ('场地尺寸与禁建区核查', '统一机位与步行线核查', '入口与目标点复核', '地形与接地约束复核'),
    'researchers': ('屋顶与体量参考', '立面与材质参考', '采光与庭院参考', '地域风格与细节参考'),
    'designers': ('整体体量与主楼布局', '屋顶轮廓与屋脊造型', '主立面与入口拱窗', '室内动线与楼梯',
                  '庭院铺装与景观', '材质与色彩搭配', '采光与通风组织', '檐口与挑檐比例',
                  '细节构件与灯具', '基础与接地处理', '门洞与通行净空', '侧翼与附楼衔接'),
    'integrators': ('整体构图与轮廓', '动线与结构衔接', '材料与细节统一'),
    'builders': ('地基与承重墙', '主楼墙体与楼层', '立面墙体与门窗洞', '结构柱梁与节点'),
    'roofers': ('主屋顶坡面', '屋脊与檐口', '附楼屋顶与天窗', '檐下支撑与排水'),
    'interiors': ('楼梯与楼层动线', '室内隔断与灯具', '入口门厅与廊道', '室内家具与陈设'),
    'landscape': ('庭院铺装与路径', '景观照明与绿植', '水景与入口前场', '围墙与户外休憩'),
    'decorators': ('门窗与雕饰', '阳台栏杆与线脚', '构件与细节装饰', '标识与灯光点缀'),
    'structural': ('承重与接地', '屋顶支撑与连接', '体素状态与版本一致性'),
    'artistic': ('比例与轮廓', '色彩与材质', '光影与预览效果'),
    'access': ('入口与门洞净空', '楼梯与楼层可达', '步行线与阻塞排查'),
    'reviewers': ('需求覆盖度', '网关与证据核对', '整体交付一致性'),
}

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


# --------------------------------------------------------------------------- 基础工具
def _store(path: Path, obj: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return path


def _load(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _safe_rel(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("文件路径必须是非空字符串")
    p = Path(text.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts or any(c in text for c in '\0:*?"<>'):
        raise ValueError(f"非法文件路径: {text}")
    return p.as_posix()


def _int(value: Any, name: str, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 必须是整数")
    if not lo <= value <= hi:
        raise ValueError(f"{name} 超出范围 [{lo},{hi}]: {value}")
    return value


def check_volume(size: Any) -> tuple[int, int, int]:
    """限制体素体积防止 OOM；大场地用草模脚本和参数化配方，不手写海量坐标。"""
    if not isinstance(size, (list, tuple)) or len(size) != 3:
        raise ValueError("size 必须是显式 [X,Y,Z]")
    sz = tuple(_int(v, "size", 1, 1024) for v in size)
    vol = sz[0] * sz[1] * sz[2]
    if vol > MAX_VOLUME:
        raise ValueError(f"场地体积 {vol} 超过上限 {MAX_VOLUME}；请用脚本写参数化草模，勿手写海量坐标")
    return sz


# --------------------------------------------------------------------------- 模式与人数
ROLE_LIMITS = {'planners': 1, 'designers': 4, 'integrators': 3, 'reviewers': 3}


def validate_team(team, cap=MAX_HEADCOUNT):
    """Explicit teams never silently lose an assigned role."""
    if not isinstance(team, dict) or set(team) != set(ROLE_LIMITS):
        raise ValueError('请分别指定规划、设计、融合和验收人数')
    for key, limit in ROLE_LIMITS.items():
        _int(team[key], key, 0, limit)
    total = 1 + sum(team.values())
    if total > cap:
        raise ValueError(f'含主管共 {total} 人，超过上限 {cap}，请减员或提高人数上限')
    if total > 1 and not team['designers']:
        raise ValueError('团队建造至少需要 1 名设计师；只用主管时请将其他角色全部设为 0')
    if team['integrators'] and team['designers'] < 2:
        raise ValueError('独立融合需要至少 2 份方案，请增加设计师或把融合人数设为 0')
    return total


def _validate_role_models(raw: Any) -> dict[str, dict[str, str]]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError('roleModels 必须是岗位到模型的映射')
    result: dict[str, dict[str, str]] = {}
    for job, spec in raw.items():
        if job not in JOB_KEYS:
            raise ValueError(f'roleModels 含未知岗位: {job}')
        if not isinstance(spec, dict) or set(spec) - {'provider', 'model'}:
            raise ValueError(f'roleModels[{job}] 只能包含 provider 与 model')
        provider, model = spec.get('provider'), spec.get('model')
        if provider is None and model is None:
            continue
        if not isinstance(provider, str) or not provider.strip() or not isinstance(model, str) or not model.strip():
            raise ValueError(f'roleModels[{job}] 必须成对提供 provider 与 model')
        result[job] = {'provider': provider.strip(), 'model': model.strip()}
    return result


def _extended_settings(ui: dict, overrides: dict, *, reuse: str, selection: str) -> dict[str, Any]:
    """13 键扩展团队：总人数与同时工作人数分开，按阶段自动分批。"""
    source = {**ui, **overrides}
    cap = parallel_limit(source)
    project_limit = _int(source.get('projectLimit', cap), 'projectLimit', 1, 128)
    auto_batch = source.get('autoBatch', True)
    if type(auto_batch) is not bool:
        raise ValueError('autoBatch 必须是布尔开关')
    token_budget = _int(source.get('tokenBudget', 0), 'tokenBudget', 0, 100_000_000)
    role_models = _validate_role_models(source.get('roleModels', {}))
    budget_cfg = {'maxAgents': cap, 'projectLimit': project_limit,
                  'autoBatch': auto_batch, 'tokenBudget': token_budget}
    if 'management' in source:
        budget_cfg['management']=normalize_management(source['management'])
    raw_team = overrides.get('customTeam', ui.get('customTeam', {}))
    auto_cfg = dict(budget_cfg, variants=source.get('variants', 3),
                    independentReview=source.get('independentReview', True))
    team = automatic_team(auto_cfg) if raw_team == {} else normalize_team(raw_team)
    total = validate_allocation(team, budget_cfg)
    stats = management_summary(team, budget_cfg) if 'management' in source else summary(team,budget_cfg)
    policy_fields = {k:source[k] for k in RUN_KEYS if k in source}
    if 'seatModels' in source:policy_fields['seatModels']=routes.normalize_seats(source['seatModels'])
    if source.get('modelPolicy','manual') not in routes.POLICIES:raise ValueError('未知模型策略')
    if source.get('draftQuality','high') not in ('auto','quick','standard','fine','high'):raise ValueError('草模精度无效')
    if source.get('scheduling','batch') not in ('batch','dependencies'):raise ValueError('调度方式无效')
    if 'management' in source:
        policy_fields.update(management=budget_cfg['management'],
                             **{key:stats[key] for key in ('extraSeats','fusionPhases','fusionCalls')})
    base = dict(MODES['master'])
    for key in base:
        if key in ui:
            base[key] = ui[key]
        if key in overrides:
            base[key] = overrides[key]
    if 'independentReview' in ui:
        base['independent_review'] = ui['independentReview']
    if 'independentReview' in overrides:
        base['independent_review'] = overrides['independentReview']
    research = bool(base['research'])
    reviewers = sum(team[j] for j in ('structural', 'artistic', 'access', 'reviewers'))
    return dict(
        mode='custom', reuse=reuse, selection=selection, headcount=total,
        subagents=total - 1, maxAgents=cap, drafts=team['designers'],
        short=bool(team['planners'] + team['researchers']),
        fuse_role=bool(team['integrators']), independent_review=bool(reviewers),
        downgraded=[], team=team, extended=True,
        projectLimit=project_limit, autoBatch=auto_batch,
        tokenBudget=token_budget, roleModels=role_models,
        stageSizes={s: sum(team[j] for j in roles) for s, roles in BUDGET_STAGES.items()},
        batchCount=stats['batchCount'], peak=stats['peak'],
        tokenEstimate=stats['tokenEstimate'], cost=stats['cost'],
        budgetExceeded=stats['budgetExceeded'],
        **policy_fields,
        variants=max(1, team['designers']),
        retries=_int(base['retries'], 'retries', 0, 3),
        research=research, extract=bool(base['extract']),
        split=bool(base['split']), memory=bool(base['memory']),
        budget=dict(max_ms=_int(base['max_ms'], 'max_ms', 10000, 3600000),
                    max_tokens=token_budget or None),
    )


def settings_for_mode(mode: str = "standard", *, reuse: str = "mixed",
                      selection: str = "auto", settings: dict | None = None,
                      explicit_mode: str | None = None, **overrides: Any) -> dict[str, Any]:
    """按含主管/融合/评审的总人数解析模式；UI ask 可由明确 mode 覆盖。"""
    ui = settings or {}
    if settings is not None and not isinstance(settings, dict):
        raise ValueError("settings 必须是字典")
    raw = explicit_mode or mode
    if ui.get("mode") == "ask" and not explicit_mode:
        raise ValueError("UI mode=ask 需先向用户确认，并由明确 --mode 覆盖")
    effective = explicit_mode or ui.get("mode") or raw
    if effective=='smart':
        raise ValueError('AI 智能组队必须先运行 studio_manager.py propose --smart，展示提案并确认')
    if effective not in MODES and effective != "custom":
        raise ValueError(f"未知模式 {effective}，可用 energy/standard/premium/master/custom")
    if reuse not in REUSES:
        raise ValueError(f"未知复用策略 {reuse}")
    if selection not in SELECTIONS:
        raise ValueError(f"未知评选方式 {selection}")

    if effective in tiers.TIERS and not overrides.get('_legacy_demo'):
        source={**ui,**overrides}
        source.setdefault('projectLimit',30)
        source.setdefault('maxAgents',6)
        team,notes=tiers.allocation(effective,source)
        prefs=source.get('management') or {}
        source.update(customTeam=team,management={'mode':'manual', 'modelLocks':prefs.get('modelLocks',[]),
                                                 'autoModels':prefs.get('autoModels',True)})
        if source.get('modelPolicy','default')=='default':
            source.update(roleModels={},seatModels={})
        cfg=_extended_settings(source,{},reuse=reuse,selection=selection)
        cfg.update(mode=effective,target=1+sum(tiers.TIERS[effective]),construction=tiers.crew(team),downgraded=notes,
                   stageBatches=management_summary(team,source)['stageBatches'])
        return cfg
    explicit_team = overrides.get('customTeam', ui.get('customTeam', {}))
    extended = (effective == 'custom' and (
        any(k in ui or k in overrides for k in EXT_SETTING_KEYS)
        or (isinstance(explicit_team, dict) and bool(set(explicit_team) - set(ROLE_LIMITS)))
        or bool(overrides.get('extended'))
        or explicit_team=={}
    ))
    if extended:
        return _extended_settings(ui, overrides, reuse=reuse, selection=selection)

    base = dict(MODES.get(effective, MODES["master"]))  # custom 按上限从大师档位降级
    for key in ("headcount", "drafts", "short", "fuse_role", "independent_review",
                "retries", "research", "extract", "split", "memory", "max_ms", "max_tokens"):
        if key in ui:
            base[key] = ui[key]
        if key in overrides:
            base[key] = overrides[key]
    if "independentReview" in ui:
        base["independent_review"] = ui["independentReview"]
    if "independentReview" in overrides:
        base["independent_review"] = overrides["independentReview"]

    cap = min(MAX_HEADCOUNT,_int(overrides.get("maxAgents", ui.get("maxAgents", MAX_HEADCOUNT)),
               "maxAgents", 1, MAX_CONCURRENT))
    headcount = _int(overrides.get("headcount", overrides.get("agents", base["headcount"])),
                     "headcount", 1, MAX_HEADCOUNT)
    if effective == "custom" and "headcount" not in overrides:
        headcount = cap
    headcount = min(headcount, cap)
    downgraded: list[str] = []
    if headcount < base["headcount"]:
        downgraded.append(f"headcount 由 {base['headcount']} 降级到上限 {headcount}")

    desired = _int(overrides.get('variants', ui.get('variants', max(1, base['drafts']))), 'variants', 1, 4)
    if effective == 'standard': desired = 1
    if headcount == 1 or effective == 'energy':
        drafts, short, fuse_role, independent_review = 0, False, False, False
    else:
        # Lead + at least two designers + integrator (+ an optional reviewer).
        fuse_role = bool(base["fuse_role"]) and headcount >= 4 + int(bool(base['independent_review'])) and desired > 1
        slots = headcount - 1 - (1 if fuse_role else 0)
        independent_review = bool(base["independent_review"])
        want_reviewer = independent_review and slots >= 2
        if independent_review and not want_reviewer:
            downgraded.append("人数不足，取消独立评审子智能体（由主管核读 0.8 闸门）")
            independent_review = False
        reviewer_n = 1 if want_reviewer else 0
        want_short = bool(base["short"])
        short = want_short and slots - reviewer_n > desired
        if want_short and not short:
            downgraded.append("人数不足，取消短任务角色")
        drafts = min(desired, slots - reviewer_n - (1 if short else 0))
        drafts = max(1, drafts)
        if desired > drafts:
            downgraded.append(f"设计稿角色由 {desired} 降级到 {drafts}")
    team = dict(planners=int(short), designers=drafts, integrators=int(fuse_role), reviewers=int(independent_review))
    explicit = explicit_team
    if effective == 'custom' and explicit != {}:
        validate_team(explicit, cap)
        team = dict(explicit)
        if 'variants' in overrides and desired != max(1,team['designers']):
            raise ValueError('已指定自定义分工，不能用 --variants 改变设计人数，请修改分工表')
        if 'independentReview' in overrides and bool(overrides['independentReview']) != bool(team['reviewers']):
            raise ValueError('已指定自定义分工，请在分工表中修改独立验收人数')
        drafts,short = team['designers'],bool(team['planners'])
        fuse_role,independent_review = bool(team['integrators']),bool(team['reviewers'])
        downgraded = []
    total = 1 + sum(team.values())
    if total > cap or total > MAX_HEADCOUNT:
        raise ValueError(f"人数计算 {total} 超出上限 {cap}")
    return dict(mode=effective, reuse=reuse, selection=selection, headcount=total,
                subagents=total - 1, maxAgents=cap, drafts=drafts, short=short,
                fuse_role=fuse_role, independent_review=independent_review,
                downgraded=downgraded,team=team,
                variants=max(1, drafts),
                retries=_int(base["retries"], "retries", 0, 3),
                research=bool(base["research"]), extract=bool(base["extract"]),
                split=bool(base["split"]), memory=bool(base["memory"]),
                budget=dict(max_ms=_int(base["max_ms"], "max_ms", 10000, 3600000),
                            max_tokens=_int(base["max_tokens"], "max_tokens", 1000, 1000000)))


def _camera_from(size: tuple[int, int, int]) -> dict[str, Any]:
    x, y, z = size
    return {"eye": [x / 2, y * 0.35, -z * 0.15], "target": [x / 2, y * 0.32, z * 0.5],
            "fov": 70.0, "source": "所有方案统一采用同一入口全景机位"}


def _role_prompt(spec: dict, plan: dict, cfg: dict) -> str:
    out = Path(plan["out"])
    owned = ", ".join(spec["owned_files"])
    size = plan["size"]
    vol = size[0] * size[1] * size[2]
    sketch = ""
    if spec["kind"] == "draft":
        sketch = (
            f"\n大场地体积={vol}（上限 {MAX_VOLUME}）：禁止手写海量坐标；"
            "请在独占草模脚本中参数化生成 blocks，再写出设计数据 JSON。"
            "主控不执行你的脚本，只读取 JSON；单份 blocks<=%d 条，超限即拒绝。" % MAX_BLOCKS
        )
    return (
        "你是 DSH 原生 subagent，参与「建筑生成」轻量化并行方案流程。只写自己的独立文件，"
        "不得改动其他角色文件、不得使用 Git、不得联网。\n"
        f"阶段={spec['stage']}；角色={spec['role']}；范围={spec['slot']}；方向={spec['direction']}。\n"
        f"需求：{plan['brief']}\n"
        f"已确认：DataVersion={plan['data_version']}，尺寸 X,Y,Z={size}。\n"
        f"模式={cfg['mode']}，总人数={cfg['headcount']}（含主管、融合、评审），"
        f"复用={cfg['reuse']}，评选={cfg['selection']}，"
        f"预算={cfg['budget']['max_ms']}ms / {cfg['budget']['max_tokens']} tokens。\n"
        f"独占文件（相对 {out}）：{owned}。\n"
        f"具体工作：{spec['task']}{sketch}\n"
        "输出要求：写入 UTF-8 JSON，schema='mc-studio/proposal/1'，字段：role、kind、slot、"
        "direction、data_version、size、plan（0.8 的 brief/origin/revision/buildings/roofs/"
        "seeds/targets/portals/views 片段）、blocks（非空气格 [x,y,z,完整方块状态] 列表，"
        "局部原点，无重复坐标；短任务可省略）、warnings、files_written。"
        "不得提交 .litematic 叠加，不得填写自评分；融合选优由 CLI 依据客观约束与数据指标决定。"
    )


def _panel(template, count, focuses):
    members = []
    for n in range(count):
        member = dict(template)
        original = member['opinion_file']
        suffix = f'-{n+1}' if n else ''
        member['role'] += suffix
        member['agent'] += suffix
        path = original.replace('.json', suffix+'.json')
        member['opinion_file'] = path
        member['owned_files'] = [path]
        member['prompt'] = member['prompt'].replace(original, path)
        if count > 1:
            member['description'] = focuses[n]
            member['prompt'] += (f"\n独立席位 {n+1}/{count}，重点：{focuses[n]}。仍须检查完整方案。"
                                 f"不读取同组意见。只写 {path}，files_written 必须为 ['{path}']。")
        members.append(member)
    return members


def _members(plan, role):
    # Keep old project files with only one integrator/reviewer readable.
    singular = plan.get(role)
    return plan.get(role+'s', [singular] if singular else [])


def _extended_role_name(job: str, index: int) -> str:
    return job if index == 0 else f'{job}-{index + 1}'


def _seat_direction(job: str, index: int, count: int) -> str:
    """同一岗位不同席位必须给出差异化方向，而不只是编号不同。"""
    focuses = SEAT_FOCUSES.get(job, (JOB_SPECS[job]['direction'],))
    base = focuses[index % len(focuses)]
    round_no = index // len(focuses)
    if round_no:
        lenses = ('入口与街道衔接','主楼与配楼关系','远景天际线','近景细部','庭院和留白','高差转换',
                  '楼层衔接','自然采光','夜间照明','屋面收口','主次动线','视线遮挡')
        priorities = ('以通行为先','以轮廓为先','以节省方块为先','以场地融合为先')
        return f'{base} · {lenses[(round_no-1)%len(lenses)]} · {priorities[(round_no-1)//len(lenses)%len(priorities)]}'
    return base


def _model_args(cfg: dict, job: str, index: int = 1) -> dict[str, str]:
    """仅显式配置的岗位携带 provider/model；未配置则完全省略，跟随 DSH。"""
    return dict(routes.resolve(cfg,job,index))


def _extended_role_prompt(spec: dict, plan: dict, cfg: dict, role: str,
                          index: int, count: int) -> str:
    out = Path(plan['out'])
    owned = ', '.join(spec['owned_files'])
    size = plan['size']
    vol = size[0] * size[1] * size[2]
    token_text = f"{cfg['tokenBudget']} tokens" if cfg['tokenBudget'] else '不限（0，派发预算上限不设限）'
    job_models = _model_args(cfg,spec['job'],index+1)
    model_text = (f"本岗位模型={job_models['provider']}/{job_models['model']}（宿主最终校验）"
                  if job_models else '跟随 DSH 会话模型；主管沿用会话')
    research_text = ('；research=false：调研仅用本地资料，禁止联网'
                     if spec['job'] == 'researchers' and not cfg['research'] else '')
    head = (
        "你是 DSH 原生 subagent，参与「建筑生成」13 岗位扩展团队。只写自己的独立文件，"
        "不得改动其他角色文件、不得使用 Git；调研岗位在 research=false 时禁止联网。\n"
        f"阶段={spec['stage']}；岗位={spec['job']}；角色={role}；分工={spec['label']}；"
        f"方向={spec['direction']}；独立席位 {index + 1}/{count}。\n"
        f"需求：{plan['brief']}\n"
        f"已确认：DataVersion={plan['data_version']}，尺寸 X,Y,Z={size}，体积={vol}。\n"
        f"总人数={cfg['headcount']}（含主管），同时工作上限={cfg['maxAgents']}，"
        f"项目人数上限={cfg['projectLimit']}，Token 预算={token_text}，"
        f"复用={cfg['reuse']}，评选={cfg['selection']}。\n"
        f"时间与模型限制：{cfg['budget']['max_ms']}ms；{model_text}{research_text}。\n"
        f"独占文件（相对 {out}）：{owned}；只把这些文件写入 files_written。\n"
        f"具体工作：{spec['task']}\n"
    )
    kind = spec['kind']
    if kind == 'short':
        return head + (
            "输出要求：写入 UTF-8 JSON，schema='mc-studio/proposal/1'，字段：role、kind='short'、"
            "slot、direction、data_version、size、notes、warnings、files_written；不写几何 blocks。"
            + ("\nresearch=false：仅使用本地资料，禁止联网。" if spec['job'] == 'researchers' and not cfg['research'] else "")
        )
    if kind == 'draft':
        return head + (
            f"\n大场地体积={vol}（上限 {MAX_VOLUME}）：禁止手写海量坐标；请在独占草模脚本中参数化生成 blocks，"
            "再写出设计数据 JSON；单份 blocks<=%d 条，超限即拒绝。不得提交 .litematic 叠加或自评分。" % MAX_BLOCKS
            + "\n输出要求：写入 UTF-8 JSON，schema='mc-studio/proposal/1'，字段：role、kind='draft'、"
              "slot、direction、data_version、size、plan（0.8 的 brief/origin/revision/buildings/roofs/"
              "seeds/targets/portals/views 片段）、blocks（必须存在且为非空气格 [x,y,z,完整方块状态] 列表，"
              "局部原点，无重复坐标）、warnings、files_written。设计稿必须有 blocks。"
        )
    if kind == 'build':
        return head + (
            f"\n施工阶段在 integrate / fuse 完成后进行。请读取 融合方案.json 与 方案对比.json，"
            f"只负责「{spec['label']}」增量部分，禁止重写整栋建筑，总成品 blocks 上限 {MAX_FUSED_BLOCKS}。"
            "\n输出要求：写入独立 UTF-8 JSON 文件（相对任务目录）："
            f"{{role:'{role}', blocks:[[x,y,z,state],...], notes:'字符串'}}。"
            "每人至少 1 格，blocks 必须全为非空气格、无重复坐标、不越界；"
            "仅允许与主体已有方块同状态补强或新增空位，冲突（不同状态覆盖）会被 assemble 拒绝覆盖；"
            "禁止提交 .litematic 叠加。"
        )
    if kind == 'integrate':
        return head + (
            "\n在 prepare / design 全部完成、主控生成 方案对比.png / 方案对比.json / 约束检查.json 后工作。"
            "请读取所有 proposals/*.json，依据客观约束与数据质量选择整体(whole)或按部件(parts)，"
            "禁止盲叠投影，禁止依赖任何自评分；若按部件，逐槽位指定角色并核查坐标冲突。"
            "\n输出要求：写入 UTF-8 JSON：{schema:'mc-studio/integrator/1', job:'integrators', "
            f"choice:'whole'|'parts', select:'role'|null, parts:{{'slot':'role'}}|null, "
            f"rationale:'依据', conflicts:[], files_written:['{spec['opinion_file']}']}}。"
        )
    return head + (
        "\n验收阶段在 build 装配与 0.8+ 交付闸门完成后进行。"
        "请读取 成品/交付审查报告.json、成品/审计报告.json、成品/*.litematic、成品/预览/总览.png、"
        "方案对比.png、融合方案.json、约束检查.json 与 施工/*.json，核对闸门 ok、sha256 与预览摘要是否匹配，"
        "围绕「" + spec['label'] + "」独立给出 pass 或 rework 意见；不得自己假设通过。"
        "\n输出要求：写入 UTF-8 JSON：{schema:'mc-studio/independent-opinion/1', "
        f"job:'{spec['job']}', verdict:'pass'|'rework', "
        "evidence:{gate_ok:bool, gate_sha256:'...', litematic_sha256:'...', comparison_sha256:'...', "
        f"fusion_sha256:'...'}}, issues:[], notes:'...', files_written:['{spec['opinion_file']}']}}。"
    )


def _make_extended_plan(brief: str, out: str | Path, cfg: dict, sz: tuple[int, int, int],
                        camera: dict | None, data_version: int) -> dict[str, Any]:
    team = cfg['team']
    base = {'brief': brief.strip(), 'out': str(Path(out).resolve()),
            'size': sz, 'data_version': data_version}
    roles: list[dict[str, Any]] = []
    builders: list[dict[str, Any]] = []
    integrators: list[dict[str, Any]] = []
    reviewers: list[dict[str, Any]] = []
    for job in JOB_KEYS:
        count = team[job]
        spec = JOB_SPECS[job]
        for n in range(count):
            role = _extended_role_name(job, n)
            if spec['kind'] in ('short', 'draft'):
                owned = [f'proposals/{role}.json', f'roles/{role}.md']
                if spec['kind'] == 'draft':
                    owned.append(f'sketches/{role}_sketch.py')
            elif spec['kind'] == 'build':
                owned = [f'施工/{role}.json']
            elif spec['kind'] == 'integrate':
                owned = [f'融合/{role}.json']
            else:
                owned = [f'评审/{role}.json']
            member = dict(spec, job=job, role=role, agent=f'mc-{role}',
                          owned_files=owned, index=n, count=count,
                          direction=_seat_direction(job, n, count),
                          slot=spec['slot'] if count == 1 else f"{spec['slot']}-{n + 1}",
                          description=f"{spec['label']} {n + 1}/{count} · {_seat_direction(job, n, count)}")
            if spec['kind'] in ('integrate', 'review'):
                member['opinion_file'] = owned[0]
            if spec['kind'] == 'short':
                member['short_task'] = True
            member['prompt'] = _extended_role_prompt(
                member, base, cfg, role, n, count)
            if spec['kind'] in ('short', 'draft'):
                roles.append(member)
            elif spec['kind'] == 'build':
                builders.append(member)
            elif spec['kind'] == 'integrate':
                integrators.append(member)
            else:
                reviewers.append(member)
    plan = {
        "schema": SCHEMA_PLAN,
        "out": str(Path(out).resolve()),
        "brief": brief.strip(),
        "data_version": data_version,
        "size": list(sz),
        "camera": camera or _camera_from(sz),
        "settings": cfg,
        "budget": {"headcount": cfg["headcount"], "subagents": cfg["subagents"],
                   "agents": cfg["subagents"], "retries": cfg["retries"],
                   "maxAgents": cfg["maxAgents"], "projectLimit": cfg["projectLimit"],
                   "tokenBudget": cfg["tokenBudget"],
                   **cfg["budget"]},
        "roles": roles,
        "builders": builders,
        "integrator": integrators[0] if integrators else None,
        "integrators": integrators,
        "reviewer": reviewers[0] if reviewers else None,
        "reviewers": reviewers,
        "slots": [r["slot"] for r in roles if r["kind"] == "draft"],
        "stage_order": list(EXTENDED_STAGES),
        "extended": True,
        "delivery_policy": "仅使用 0.8+ deliver.py / review_gate.py 验收最终成品，非并行整栋复制",
    }
    return plan


def make_plan(brief: str, out: str | Path, *, mode: str = "standard",
              reuse: str = "mixed", selection: str = "auto", solo: bool = False,
              settings: dict | None = None, explicit_mode: str | None = None,
              data_version: int, size: tuple[int, int, int] | list[int],
              camera: dict | None = None, **overrides: Any) -> dict[str, Any]:
    """显式要求版本与尺寸；规划按阶段派发的角色、独立文件与预算。"""
    if not isinstance(brief, str) or not brief.strip():
        raise ValueError("brief 不能为空")
    if isinstance(data_version, bool) or not isinstance(data_version, int) or data_version <= 0:
        raise ValueError("必须显式输入已核对的正整数 --data-version")
    sz = check_volume(size)
    cfg = settings_for_mode("energy" if solo else mode, reuse=reuse, selection=selection,
                            settings=settings,
                            explicit_mode="energy" if solo else explicit_mode, **overrides)
    if cfg.get('extended'):
        if cfg.get('draftQuality')=='auto':
            from studio_drafts import choose
            cfg['draftQuality']=choose(brief,sz,cfg,focus=overrides.get('draftFocus','auto'))
            cfg['managedDrafts']=True
        elif (settings or {}).get('managedDrafts'):
            cfg['managedDrafts']=True
        plan = _make_extended_plan(brief, out, cfg, sz, camera, data_version)
        plan['batches'] = _batches(plan)
        return plan
    roles: list[dict[str, Any]] = []
    if cfg["short"]:
        s = dict(SHORT_SPEC, stage="design")
        s["agent"] = f"mc-{s['role']}"
        s["owned_files"] = [f"proposals/{s['role']}.json", f"roles/{s['role']}.md"]
        s["prompt"] = _role_prompt(s, {"brief": brief.strip(), "out": str(out),
                                       "size": sz, "data_version": data_version}, cfg)
        s["short_task"] = True
        roles.append(s)
    for spec in DRAFT_SPECS[:cfg["drafts"]]:
        d = dict(spec, stage="design")
        d["agent"] = f"mc-{d['role']}"
        d["owned_files"] = [f"proposals/{d['role']}.json", f"roles/{d['role']}.md",
                            f"sketches/{d['role']}_sketch.py"]
        d["prompt"] = _role_prompt(d, {"brief": brief.strip(), "out": str(out),
                                       "size": sz, "data_version": data_version}, cfg)
        d["short_task"] = False
        roles.append(d)
    integrator = None
    if cfg["fuse_role"]:
        integrator = dict(INTEGRATOR_SPEC, stage="integrate",
                          description="独立融合角色：接收同机位对比后选整体或部件")
        integrator["prompt"] = (
            "你是独立融合 subagent（阶段 integrate）。在 design 阶段全部完成、主控已生成 "
            "方案对比.png / 方案对比.json / 约束检查.json 后工作。\n"
            f"需求：{brief.strip()}；DataVersion={data_version}，尺寸={list(sz)}。\n"
            f"只写独占文件（相对 {out}）：{integrator['opinion_file']}。\n"
            "请读取 方案对比.png（同机位缩略图）、方案对比.json、约束检查.json 和所有 "
            "proposals/*.json，依据客观约束与数据质量选择整体(whole)或按部件(parts)；"
            "禁止盲叠投影，禁止依赖任何自评分。若按部件，逐槽位指定角色并核查坐标冲突。\n"
            "写出 UTF-8 JSON：{schema:'mc-studio/integrator/1', choice:'whole'|'parts', "
            "select:'role'|null, parts:{'slot':'role'}|null, rationale:'依据', conflicts:[], "
            "files_written:['融合/融合意见.json']}。"
        )
    reviewer = None
    if cfg["independent_review"]:
        reviewer = dict(REVIEWER_SPEC, stage="review",
                        description="独立评审角色：成品出来后读取闸门与意见")
        reviewer["prompt"] = (
            "你是独立评审 subagent（阶段 review），必须在最终成品生成并跑完 0.8 闸门后工作。\n"
            f"需求：{brief.strip()}；DataVersion={data_version}，尺寸={list(sz)}。\n"
            f"只写独占文件（相对 {out}）：{reviewer['opinion_file']}。\n"
            "请读取 成品/交付审查报告.json、成品/审计报告.json、成品/*.litematic、"
            "成品/预览/总览.png、方案对比.png、融合方案.json、融合/融合意见.json（如有）与 约束检查.json，"
            "核对闸门 ok、sha256 与预览摘要是否匹配，独立给出通过或返工意见；不得自己假设通过。\n"
            "写出 UTF-8 JSON：{schema:'mc-studio/independent-opinion/1', verdict:'pass'|'rework', "
            "evidence:{gate_ok:bool, gate_sha256:'...', litematic_sha256:'...', comparison_sha256:'...', fusion_sha256:'...'}, "
            "issues:[], notes:'...', files_written:['评审/独立意见.json']}。"
        )
    integrators = _panel(integrator, cfg['team']['integrators'],
                         ('融合 · 整体构图与轮廓', '融合 · 动线与结构衔接', '融合 · 材料与细节统一'))
    reviewers = _panel(reviewer, cfg['team']['reviewers'],
                       ('验收 · 需求与视觉', '验收 · 支撑与玩家通行', '验收 · 室内与版本一致性'))
    return {
        "schema": SCHEMA_PLAN,
        "out": str(Path(out).resolve()),
        "brief": brief.strip(),
        "data_version": data_version,
        "size": list(sz),
        "camera": camera or _camera_from(sz),
        "settings": cfg,
        "budget": {"headcount": cfg["headcount"], "subagents": cfg["subagents"],
                   "agents": cfg["subagents"], "retries": cfg["retries"],
                   **cfg["budget"]},
        "roles": roles,
        "integrator": integrators[0] if integrators else None, 'integrators':integrators,
        "reviewer": reviewers[0] if reviewers else None, 'reviewers':reviewers,
        "slots": [r["slot"] for r in roles if r["kind"] == "draft"],
        "stage_order": (["design", "preview", "check", "integrate", "fuse", "deliver", "review"]
                        if integrator else ["design", "preview", "check", "fuse", "deliver", "review"]),
        "delivery_policy": "仅使用 0.8+ deliver.py / review_gate.py 验收最终成品，非并行整栋复制",
    }


def _dispatch_calls(plan: dict, *, stage: str = "design",
                    rework_issues: dict[str, list[str]] | None = None) -> list[dict[str, Any]]:
    """按阶段生成 DSH 原生工具调用参数（不执行）。"""
    if plan.get('extended'):
        if stage in EXTENDED_STAGES:
            if stage=='integrate' and 'design' not in plan['settings'].get('fusionPhases',['design']):
                return []
            members = plan.get('builders', []) if stage == 'build' else _members(
                plan, 'integrator' if stage == 'integrate' else 'reviewer')
            if stage == 'prepare':
                members = [r for r in plan.get('roles', []) if r.get('stage') == 'prepare']
            elif stage == 'design':
                members = [r for r in plan.get('roles', []) if r.get('stage') == 'design']
            cfg = plan.get('settings', {})
            return [{"tool": "subagent", "stage": stage, "job": r['job'], "role": r['role'],
                     "args": {"description": r['description'], "name": r['agent'],
                              "prompt": r['prompt'], **_model_args(cfg, r['job'],r.get('index',0)+1)}}
                    for r in members]
        if stage == 'rework':
            valid = {r['role'] for r in plan.get('roles', []) if r.get('kind') == 'draft'}
            return [{"tool": "send_message", "stage": "rework", "role": role,
                     "args": {"agent": f"mc-{role}",
                              "message": "有限返工，只改独占文件并更新意见/设计数据 JSON：\n- "
                                         + "\n- ".join(issues)}}
                    for role, issues in (rework_issues or {}).items()
                    if issues and role in valid]
        return []
    if stage == "design":
        return [{"tool": "subagent", "stage": "design", "role": r["role"],
                 "args": {"description": f"{r['role']}: {r['direction']}",
                          "name": r["agent"], "prompt": r["prompt"]}}
                for r in plan["roles"]]
    if stage in ('integrate','review'):
        members = _members(plan, 'integrator' if stage=='integrate' else 'reviewer')
        return [{"tool": "subagent", "stage": stage, "role": r["role"],
                 "args": {"description": r["description"], "name": r["agent"],
                          "prompt": r["prompt"]}} for r in members]
    if stage == "rework":
        role_names = {r["role"] for r in plan["roles"]}
        return [{"tool": "send_message", "stage": "rework", "role": role,
                 "args": {"agent": f"mc-{role}",
                          "message": "有限返工，只改独占文件并更新意见/设计数据 JSON：\n- "
                                     + "\n- ".join(issues)}}
                for role, issues in (rework_issues or {}).items()
                if issues and role in role_names]
    return []


def dispatch_calls(plan: dict, *, stage='design', rework_issues=None):
    """Keep stored 1.4 role identities intact; enrich only the outgoing brief."""
    calls = _dispatch_calls(plan,stage=stage,rework_issues=rework_issues)
    cfg=plan['settings']
    roles={r['role']:r for r in plan['roles']}
    design_mode=cfg.get('management',{}).get('collaboration',{}).get('designers','compete')
    for call in calls:
        args=call['args']
        if stage=='design' and roles[call['role']]['kind']=='draft' and design_mode!='split':
            args['prompt']+='\n整案设计：分配的方向是侧重点，不是只做一个局部。独立交出可比较的完整草模，覆盖地形、主次建筑、园林、入口路径与配色；给出轮廓、空间体验和施工衔接理由。不可只换色。'
        if stage=='build':
            args['prompt']=args['prompt'].replace(f'总成品 blocks 上限 {MAX_FUSED_BLOCKS}。',
                '不规则 blocks 合计≤30万条；规则部分可另交 fills:[[x0,x1,y0,y1,z0,z1,state],...] 闭区间，合计≤10万盒；只交 fills 时 blocks=[]。')
        if stage=='review':
            args['prompt']+='\n核对总平面保护区、同机位对比和巡检图（若有）。从玩家眼高检查主路是否直入内厅、建筑背面、室内用途、地形与景观分层。返工逐项写具体坐标、责任岗位、理由，缺证据不通过。'
    return calls


def roster(out: Path, plan: dict, confirmed: str | None = None, *, accept_lead=False) -> dict:
    """Summarize the plan without tool arguments. Only the lead records user assent."""
    cfg = plan['settings']
    import studio_zones as zones
    site=out/'总体规划.json'
    issues=zones.validate(out,plan)
    if not issues and cfg.get('scheduling')=='dependencies':
        from studio_schedule import validate
        issues=validate(out,plan)
    if issues:raise ValueError('; '.join(issues[:3]))
    frozen=dict(plan,site_sha256=_sha256(site)) if site.is_file() else plan
    digest = hashlib.sha256(json.dumps(frozen, ensure_ascii=False, sort_keys=True,
                                      separators=(',', ':')).encode('utf8')).hexdigest()
    receipt = out / '分工确认.json'
    gaps=tiers.shortages(plan,_load(site) if site.is_file() else None)
    if accept_lead and not confirmed:
        raise ValueError('须在用户明确接受主管补位后，同时提供已展示的分工摘要')
    if confirmed is not None:
        if confirmed != digest:
            raise ValueError('分工与展示的计划不一致，请重新展示并确认')
        if cfg['subagents'] and (not gaps or accept_lead):
            _store(receipt, dict(digest=digest,acceptedGaps=gaps))
    prior = _load(receipt) if receipt.is_file() else {}
    approved = prior.get('digest')==digest and (not gaps or prior.get('acceptedGaps')==gaps)
    status = ('solo' if not cfg['subagents'] else
              'confirmed' if approved else 'staffing_required' if gaps else 'confirmation_required')
    groups = {'short':'planners', 'draft':'designers', 'integrate':'integrators', 'review':'reviewers'}
    rows = []
    for group in ('roles','integrators','builders','reviewers'):
        for member in plan.get(group, []):
            job = member.get('job') or groups[member['kind']]
            rows.append(dict(stage=member['stage'], job=JOB_SPECS[job]['label'],
                             agent=member['agent'], model=_model_args(cfg,job,member.get('index',0)+1) or '跟随 DSH 默认',
                             work=member.get('direction') or member.get('description') or JOB_SPECS[job]['task']))
    by_model = {}
    by_stage = {}
    for row in rows:
        model = row['model']
        key = (model['provider'],model['model']) if isinstance(model,dict) else None
        if key not in by_model:
            by_model[key] = dict(code=f'M{len(by_model)+1}', model=model, count=0, jobs={})
        bucket = by_model[key]
        bucket['count'] += 1
        bucket['jobs'][row['job']] = bucket['jobs'].get(row['job'],0) + 1
        row['modelCode'] = bucket['code']
        by_stage.setdefault(row['stage'],[]).append(row['agent'])
    return dict(status=status, digest=digest, calls=[], team=cfg['team'],
                modelPolicy=cfg.get('modelPolicy','legacy'),modelRouting=cfg.get('modelRouting'),
                parallelMode=cfg.get('parallelMode','custom'),maxAgents=cfg.get('maxAgents'),
                scheduling=cfg.get('scheduling','batch'),draftQuality=cfg.get('draftQuality','high'),
                construction=len(plan.get('builders',[])),shortages=gaps,
                choices=tiers.CHOICES if status=='staffing_required' else [],
                target=cfg.get('target'),downgraded=cfg.get('downgraded',[]),
                tokenEstimate=cfg.get('tokenEstimate'),tokenBudget=cfg.get('tokenBudget'),
                duties=zones.duties(plan),gaps=zones.gaps(plan),scopes=zones.scopes(out,plan),
                modelGroups=list(by_model.values()), stageGroups=by_stage,
                headcount=cfg['headcount'] + cfg.get('extraSeats',0), lead=1,
                order=plan['stage_order'], members=rows, fusionPhases=cfg.get('fusionPhases',[]),
                reusePanel=cfg.get('management',{}).get('reusePanel',True),
                hint='先按模型汇总，再按阶段列岗位、成员和具体区域职责；另列主管与额外融合席位。确认前不得委派。')


def staged_dispatch(plan: dict) -> dict[str, Any]:
    if plan.get('extended'):
        batches = _batches(plan)
        return {"native_tools": NATIVE_TOOLS,
                "note": "扩展团队按 prepare→design→integrate→build→review 顺序受控分批派发；"
                        "仅作计划，先用 roster 展示并确认分工，再用 studio_run.py next 逐批执行",
                "sequence": plan['stage_order'],
                "stages": {s: dispatch_calls(plan, stage=s) for s in EXTENDED_STAGES},
                "batches": batches, "batchCount": len(batches),
                "peak": plan['settings'].get('peak'),
                "runner": "studio_run.py next", "extended": True}
    return {"native_tools": NATIVE_TOOLS,
            "note": "仅作计划，先用 roster 展示并确认分工，按 stage_order 分阶段真实派发，不轮询",
            "sequence": plan["stage_order"],
            "stages": {s: dispatch_calls(plan, stage=s) for s in ("design", "integrate", "review")}}


def _batches(plan: dict) -> list[dict[str, Any]]:
    """按同时工作上限把各阶段拆成顺序批次，供 studio_run.py next 逐批派发。"""
    cfg = plan.get('settings', {})
    slots = max(1, _int(cfg.get('maxAgents', MAX_HEADCOUNT), 'maxAgents', 1, MAX_CONCURRENT) - 1)
    batches: list[dict[str, Any]] = []
    for stage in EXTENDED_STAGES:
        calls = dispatch_calls(plan, stage=stage)
        for i in range(0, len(calls), slots):
            batches.append({"stage": stage, "index": i // slots + 1,
                            "count": len(calls[i:i + slots]), "calls": calls[i:i + slots]})
    return batches


def load_build_outputs(out: str | Path, plan: dict | None = None) -> dict[str, dict]:
    """读取施工阶段各角色独占 JSON；总块数与非空气、越界、冲突由 validate_build_outputs 检查。"""
    out = Path(out)
    plan = plan or _load(out / '任务清单.json')
    builders = plan.get('builders', [])
    result: dict[str, dict] = {}
    for member in builders:
        path = out / member['owned_files'][0]
        if path.is_file():
            result[member['role']] = _load(path)
    return result


def validate_build_outputs(out: str | Path, plan: dict | None = None) -> list[str]:
    """施工产出必须是非空非空气增量，且不得与主体已有不同状态冲突覆盖。"""
    out = Path(out)
    plan = plan or _load(out / '任务清单.json')
    if not any((out/m['owned_files'][0]).is_file() for m in plan.get('builders',[])):
        return []
    fusion = _load(out / '融合方案.json') if (out / '融合方案.json').is_file() else {}
    from studio_bulk import assemble
    try:
        assemble(out,plan,fusion,require_all=False)
    except (ValueError,TypeError,KeyError,OSError) as exc:
        return [str(exc)]
    return []


# --------------------------------------------------------------------------- 设计数据 → Grid
def grid_from_design(design: dict[str, Any]) -> Any:
    """把纯 JSON 设计数据重建为 Grid；不执行角色脚本。"""
    from mcgen import Grid
    size = check_volume(design.get("size"))
    blocks = design.get("blocks")
    if not isinstance(blocks, list):
        raise ValueError("设计数据缺少 blocks 列表，无法用于最终 build")
    limit = MAX_FUSED_BLOCKS if design.get('schema') == SCHEMA_FUSION else MAX_BLOCKS
    if len(blocks) > limit:
        raise ValueError(f"blocks 超过上限 {limit}")
    g = Grid(*size)
    occupied = set()
    for item in blocks:
        if not isinstance(item, (list, tuple)) or len(item) != 4:
            raise ValueError("blocks 条目必须是 [x,y,z,state]")
        x, y, z, state = item
        for v, bound in zip((x, y, z), size):
            if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < bound:
                raise ValueError(f"坐标越界或非整数: {item}")
        if not isinstance(state, str) or not state or "\n" in state:
            raise ValueError(f"方块状态非法: {state!r}")
        if (x,y,z) in occupied:
            raise ValueError(f'重复坐标: {(x,y,z)}')
        occupied.add((x,y,z))
        g.put(x, y, z, state)
    if 'fills' in design:
        if design.get('schema')!=SCHEMA_FUSION or 'contributions' not in design:
            raise ValueError('fills 只允许用于施工装配，草稿只用 blocks')
        from studio_bulk import place
        place(g,design['fills'],remaining=3*math.prod(size))
    return g


def _plan_fragment(design: dict) -> dict:
    frag = design.get("plan")
    if not isinstance(frag, dict):
        raise ValueError(f"{design.get('role')} 缺少 0.8 plan 片段")
    for key in ("brief", "origin", "revision", "buildings", "roofs", "seeds", "targets", "portals", "views"):
        if key not in frag:
            raise ValueError(f"plan 片段缺少字段 {key}")
    return frag


def load_proposals(out: str | Path) -> dict[str, dict]:
    folder = Path(out) / "proposals"
    if not folder.is_dir():
        return {}
    result = {}
    for path in sorted(folder.glob("*.json")):
        data = _load(path)
        if data.get("schema") != SCHEMA_PROPOSAL:
            raise ValueError(f"{path.name} schema 不是 {SCHEMA_PROPOSAL}")
        role = data.get("role")
        if not isinstance(role, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", role):
            raise ValueError(f"{path.name} role 非法: {role!r}")
        if role in result:
            raise ValueError(f"重复角色设计稿: {role}")
        data.setdefault("file", f"proposals/{path.name}")
        result[role] = data
    return result


def proposal_metrics(data: dict, plan: dict) -> dict[str, Any]:
    """客观数据指标，不含任何自评分。"""
    blocks = data.get("blocks", []) if isinstance(data.get("blocks"), list) else []
    coords: dict[tuple[int, int, int], str] = {}
    duplicates = conflicts = oob = 0
    size = plan.get("size", data.get("size", [0, 0, 0]))
    for b in blocks:
        if not isinstance(b, (list, tuple)) or len(b) != 4:
            conflicts += 1
            continue
        x, y, z, state = b
        if not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v < bound
                   for v, bound in zip((x, y, z), size)):
            oob += 1
            continue
        key = (x, y, z)
        if key in coords:
            duplicates += 1
            if coords[key] != state:
                conflicts += 1
        else:
            coords[key] = state
    frag = data.get("plan", {}) if isinstance(data.get("plan"), dict) else {}
    return {"blocks": len(blocks), "duplicates": duplicates, "internal_conflicts": conflicts,
            "out_of_bounds": oob, "anomalies": duplicates + conflicts + oob,
            "palette_states": len({b[3] for b in blocks if isinstance(b, (list, tuple)) and len(b) == 4}),
            "targets": len(frag.get("targets", [])), "views": len(frag.get("views", [])),
            "buildings": len(frag.get("buildings", []))}


# --------------------------------------------------------------------------- 统一方案预览
def render_comparison(out: str | Path, *, camera: dict | None = None,
                       width: int = 240, height: int = 150, max_tiles: int = 16,
                       max_sheet_pixels: int = 3_000_000) -> dict[str, Any]:
    """同机位缩略方案比较图：逐份独立渲染，绝不叠投影，控制大团队峰值内存。"""
    from PIL import Image, ImageDraw
    from mcgen import render
    out = Path(out)
    plan = _load(out / "任务清单.json")
    proposals = load_proposals(out)
    cam = camera or plan.get("camera") or _camera_from(tuple(plan["size"]))
    eye, target = cam["eye"], cam["target"]
    thumb_dir = out / "对比"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    tiles: list[Path] = []
    entries = []
    draft_roles = [r["role"] for r in plan["roles"] if r.get("kind") == "draft"]
    # 大量设计稿时缩小单张缩略图并限制实际渲染张数，避免同时持有大量画布/Grid
    if len(draft_roles) > 8:
        scale = min(1.0, math.sqrt(8.0 / max(1, len(draft_roles))))
        width = max(96, int(width * scale))
        height = max(60, int(height * scale))
    rendered = 0
    for role in [r["role"] for r in plan["roles"]]:
        data = proposals.get(role)
        if not data or data.get("kind") == "short" or not isinstance(data.get("blocks"), list):
            entries.append({"role": role, "kind": "short" if data else "missing",
                            "image": None, "reason": "短任务/无几何，不参与同机位图像对比"})
            continue
        if rendered >= max(1, max_tiles):
            entries.append({"role": role, "kind": "draft", "image": None,
                            "blocks": len(data["blocks"]),
                            "reason": f"同机位缩略图上限 {max_tiles}，仅记录客观指标"})
            continue
        g = grid_from_design(data)
        png = thumb_dir / f"{role}.png"
        render.render_perspective(g, str(png), eye=eye, target=target,
                                  fov=float(cam.get("fov", 70.0)), width=width, height=height,
                                  colors=data.get("plan", {}).get("colors"),
                                  max_dist=math.dist(eye, target) + max(g.X, g.Y, g.Z))
        label = f"{role} | {len(data['blocks'])} blocks | {data.get('direction_ascii', '')[:24]}"
        tile = thumb_dir / f"tile_{role}.png"
        top = thumb_dir / f"plan_{role}.png"
        render.render_top(g,str(top),width=width,max_height=height,colors=data.get('plan',{}).get('colors'))
        canvas = Image.new("RGB", (width, 2*height + 24), (245, 246, 248))
        with Image.open(png) as im:
            canvas.paste(im.convert("RGB"), (0, 24))
        with Image.open(top) as im:
            im.thumbnail((width,height))
            canvas.paste(im.convert('RGB'), ((width-im.width)//2,24+height+(height-im.height)//2))
        ImageDraw.Draw(canvas).text((6, 6), label.encode("ascii", "replace").decode("ascii"),
                                    fill=(28, 32, 38))
        canvas.save(tile)
        del g, canvas
        tiles.append(tile)
        rendered += 1
        entries.append({"role": role, "kind": "draft", "image": f"对比/{role}.png",
                        'plan_view':f'对比/plan_{role}.png', 'plan_sha256':_sha256(top),
                        "tile": f"对比/tile_{role}.png", "blocks": len(data["blocks"]),
                        "sha256": _sha256(png), "direction": data.get("direction", "")})
    sheet = out / "方案对比.png"
    if tiles:
        cols = min(2, len(tiles))
        rows = math.ceil(len(tiles) / cols)
        with Image.open(tiles[0]) as im:
            tw, th = im.size
        if cols * rows * tw * th * 3 > max_sheet_pixels:
            factor = math.sqrt(max_sheet_pixels / (cols * rows * tw * th * 3))
            tw, th = max(48, int(tw * factor)), max(32, int(th * factor))
        board = Image.new("RGB", (cols * tw, rows * th), (255, 255, 255))
        for i, tile in enumerate(tiles):
            with Image.open(tile) as im:
                board.paste(im.convert("RGB").resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        board.save(sheet)
    result = {"schema": "mc-studio/comparison/1", "camera": cam, "sheet": "方案对比.png",
              "sheet_sha256": _sha256(sheet) if sheet.is_file() else None,
              "entries": entries, "stacking": False}
    _store(out / "方案对比.json", result)
    return result


# --------------------------------------------------------------------------- 约束检查
def check_constraints(out: str | Path) -> dict[str, Any]:
    """检查模式人数预算、文件隔离、数据版本、非盲叠、体积与可构建性。"""
    out = Path(out)
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    plan_p = out / "任务清单.json"
    if not plan_p.is_file():
        return {"ok": False, "errors": ["缺少 任务清单.json"], "checks": []}
    plan = _load(plan_p)
    cfg = plan.get("settings", {})
    add("plan_schema", plan.get("schema") == SCHEMA_PLAN, SCHEMA_PLAN)
    add("mode_valid", cfg.get("mode") in MODES or cfg.get("mode") == "custom", cfg.get("mode"))
    add("explicit_version_size", isinstance(plan.get("data_version"), int)
        and plan["data_version"] > 0 and len(plan.get("size", [])) == 3,
        f"DataVersion={plan.get('data_version')} size={plan.get('size')}")
    roles = plan.get("roles", [])
    integrators, reviewers = _members(plan,'integrator'), _members(plan,'reviewer')
    builders = plan.get('builders', [])
    headcount = 1 + len(roles) + len(builders) + len(integrators) + len(reviewers)
    cap = cfg.get("maxAgents", MAX_HEADCOUNT)
    if cfg.get('extended'):
        try:
            validated = validate_allocation(cfg['team'], cfg)
            if 'management' in cfg: management_summary(cfg['team'],cfg)
            alloc_ok = validated == headcount == cfg['headcount']
            alloc_detail = f"总人数={headcount} <= {cfg['projectLimit']}，同时工作上限={cap}"
        except Exception as exc:  # noqa: BLE001
            alloc_ok, alloc_detail = False, str(exc)
        add("headcount_budget", alloc_ok, alloc_detail)
        actual = {job: 0 for job in JOB_KEYS}
        for r in roles + builders + integrators + reviewers:
            if r.get('job') in actual:
                actual[r['job']] += 1
        expected = normalize_team(cfg['team'])
        add("staged_integrator_reviewer", actual == expected
            and bool(integrators) == bool(cfg.get('fuse_role'))
            and bool(reviewers) == bool(cfg.get('independent_review')),
            '13 岗位按 prepare/design/integrate/build/review 阶段独立派发')
        model_ok = all(job in JOB_KEYS for job in (cfg.get('roleModels') or {}))
        add('role_models_valid', model_ok, '分岗位模型限定在 13 键内，空白跟随 DSH')
    else:
        add("headcount_budget", 1 <= headcount <= cap <= MAX_HEADCOUNT and headcount==cfg['headcount'],
            f"headcount={headcount}(含主管/融合/评审) <= {cap}; energy={cfg.get('mode')=='energy'}")
        actual_team = dict(planners=sum(r['kind']=='short' for r in roles), designers=sum(r['kind']=='draft' for r in roles),
                           integrators=len(integrators), reviewers=len(reviewers))
        add("staged_integrator_reviewer",
            bool(integrators) == bool(cfg.get('fuse_role')) and actual_team == cfg.get('team',actual_team)
            and bool(reviewers) == bool(cfg.get('independent_review')),
            "融合与独立评审按实际席位分阶段派发")
    add("energy_zero_subagents", cfg.get("mode") != "energy" or headcount == 1,
        "energy 仅主管，无子智能体" if cfg.get("mode") == "energy" else "非 energy")
    add("budget_retries", 0 <= cfg.get("retries", -1) <= 3, f"retries={cfg.get('retries')}")
    add("delivery_policy", "deliver.py" in plan.get("delivery_policy", "")
        and "review_gate.py" in plan.get("delivery_policy", ""),
        "最终成品仅走 0.8+ 交付闸门")

    owned: list[str] = []
    names: list[str] = []
    agents: list[str] = []
    iso_ok = True
    for r in roles + builders + integrators + reviewers:
        names.append(r.get("role"))
        agents.append(r.get("agent"))
        for f in r.get("owned_files", []):
            try:
                owned.append(_safe_rel(f))
            except ValueError:
                iso_ok = False
    if cfg.get('extended'):
        candidates=builders
        if 'management' in cfg and any((out/m['owned_files'][0]).is_file() for m in builders):
            from studio_fusion import selected_builders
            candidates=selected_builders(out,plan)
        build_errors = validate_build_outputs(out, dict(plan,builders=candidates))
        add('build_incremental', not build_errors,
            '施工文件均为非空气增量且无不同状态覆盖' if not build_errors else '; '.join(build_errors[:3]))
    add("file_isolation", iso_ok and len(set(owned)) == len(owned)
        and len(set(names)) == len(names) and len(set(agents)) == len(agents),
        f"{len(owned)} 个独立文件，{len(names)} 个角色，无重叠/越界")
    draft_roles = [r["role"] for r in roles if r["kind"] == "draft"]
    add("solo_compatible", cfg.get("mode") != "energy" or not roles,
        "energy 单人模式保留" if cfg.get("mode") == "energy" else "并行模式")

    proposals = load_proposals(out)
    errors = []
    version_ok = size_ok = no_stack = buildable = writes_ok = True
    role_by_name = {r["role"]: r for r in roles}
    for role, data in proposals.items():
        spec = role_by_name.get(role)
        if spec is None:
            buildable = False
            errors.append(f"未知角色设计稿: {role}")
            continue
        if data.get("schema") != SCHEMA_PROPOSAL:
            buildable = False
            errors.append(f"{role} schema 不匹配")
        if data.get("data_version") != plan.get("data_version"):
            version_ok = False
            errors.append(f"{role} data_version 不一致")
        if data.get("size") != plan.get("size"):
            size_ok = False
            errors.append(f"{role} size 不一致")
        written = data.get("files_written", [])
        allow = set(spec.get("owned_files", [])) | {data.get("file")}
        if any(_safe_rel(f) not in allow for f in written):
            writes_ok = False
            errors.append(f"{role} 写入超出独占文件")
        if any(str(f).lower().endswith(".litematic") for f in list(written) + list(spec.get("owned_files", []))):
            no_stack = False
            errors.append(f"{role} 试图直接提交投影叠加")
        if "stack" in data or "merge_litematic" in data or "selection_score" in data:
            no_stack = False
            errors.append(f"{role} 含叠加或自评分字段")
        if spec["kind"] == "draft":
            try:
                _plan_fragment(data)
                if isinstance(data.get("blocks"), list):
                    from studio_rounds import quality_for, QUALITY_LIMITS
                    level=quality_for(out,plan,role)
                    if not data['blocks'] or len(data['blocks'])>QUALITY_LIMITS[level]:
                        raise ValueError(f'{role} 的 {level} 草稿须有 1–{QUALITY_LIMITS[level]} 个方块，缩尺或精简后重交')
                    grid_from_design(data)
                else:
                    buildable = False
                    errors.append(f"{role} 缺少 blocks 设计数据")
            except Exception as exc:  # noqa: BLE001
                buildable = False
                errors.append(f"{role} 设计数据不可构建: {exc}")
    for role in draft_roles:
        if role not in proposals:
            buildable = False
            errors.append(f"缺少设计稿 {role}.json")
    add("data_version_consistent", version_ok, "; ".join(errors) or "全部一致")
    add("size_consistent", size_ok, "全部与任务清单一致" if size_ok else "尺寸冲突")
    add("owned_writes_only", writes_ok, "角色只写独占文件" if writes_ok else "越界写入")
    add("no_projection_stacking", no_stack, "无 .litematic 叠加/自评分")
    add("design_data_buildable", buildable and not errors, "; ".join(errors) or "全部可重建 Grid 与 plan")

    result = {"ok": all(c["ok"] for c in checks), "checks": checks,
              "errors": [f"{c['name']}: {c['detail']}" for c in checks if not c["ok"]],
              "roles": {r: proposal_metrics(d, plan) for r, d in proposals.items()}}
    _store(out / "约束检查.json", result)
    return result


# --------------------------------------------------------------------------- 独立融合
def _rank(proposals: dict[str, dict], plan: dict) -> list[str]:
    """客观选优：约束通过、异常最少、数据指标完备；绝不依赖自评分。"""
    drafts = [r["role"] for r in plan["roles"] if r["kind"] == "draft"]
    def score(role: str) -> tuple:
        d = proposals.get(role, {})
        m = proposal_metrics(d, plan)
        valid = (d.get("schema") == SCHEMA_PROPOSAL
                 and d.get("data_version") == plan["data_version"]
                 and d.get("size") == plan["size"]
                 and isinstance(d.get("blocks"), list)
                 and isinstance(d.get("plan"), dict))
        return (int(valid), -m["anomalies"], m["palette_states"], m["targets"],
                m["views"], m["buildings"], -m["blocks"], role)
    return sorted(drafts, key=score, reverse=True)


def _opinions(out, plan, role, schema):
    members = _members(plan, role)
    cfg = plan.get('settings', {})
    if cfg.get('extended'):
        expected = sum(cfg['team'][j] for j in JOB_SPECS
                       if JOB_SPECS[j]['kind'] == ('integrate' if role == 'integrator' else 'review'))
        if len(members) != expected:
            raise ValueError('意见席位与计划不符')
    else:
        count = cfg.get('team', {}).get(role+'s', int(bool(plan.get(role))))
        if len(members) != count:
            raise ValueError('意见席位与计划不符')
        template = INTEGRATOR_SPEC if role == 'integrator' else REVIEWER_SPEC
    for n, member in enumerate(members):
        path = member['opinion_file']
        if not cfg.get('extended'):
            template = INTEGRATOR_SPEC if role == 'integrator' else REVIEWER_SPEC
            expected_path = template['opinion_file'].replace('.json', f'-{n+1}.json') if n else template['opinion_file']
            if path != expected_path:
                raise ValueError('意见文件与分工不一致')
        op = _load(out/path) if (out/path).is_file() else None
        if not isinstance(op,dict) or op.get('schema')!=schema or (len(members) > 1 and op.get('files_written')!=[path]):
            op = None
        yield path,op


def _consensus(out, plan, overridden):
    if 'design' not in plan['settings'].get('fusionPhases',['design']):return None,{}
    votes = {}
    choices = {}
    valid = {r['role'] for r in plan['roles'] if r['kind']=='draft'}
    for path,op in _opinions(out,plan,'integrator',SCHEMA_INTEGRATOR):
        if op is None:
            raise ValueError(f'缺少独立融合角色意见或格式错误：{path}，请先派发 integrate 阶段')
        choice,select,parts = op.get('choice'),op.get('select'),op.get('parts')
        if choice=='whole' and isinstance(select,str) and select in valid and not parts:
            vote = {'choice':'whole','select':select}
        elif choice=='parts' and isinstance(parts,dict) and parts and not select and all(
                slot and isinstance(r,str) and r in valid for slot,r in parts.items()):
            vote = {'choice':'parts','parts':parts}
        elif choice=='auto' and not parts and not select and len(_members(plan,'integrator'))==1:
            vote = {'choice':'auto'}
        else:
            raise ValueError(f'{path}：请明确选择有效的整稿或部件组合')
        votes[path] = vote
        key=json.dumps(vote,sort_keys=True,ensure_ascii=False)
        choices[key] = choices.get(key,0)+1
    if not votes: return None, votes
    winner = max(choices,key=choices.get)
    if choices[winner]*2 <= len(votes) and not overridden:
        if not plan['settings'].get('management',{}).get('askConflict',True):
            raise ValueError('融合意见未过半，主管对照原需求裁决并记录依据后用 --select 或 --parts：'+str(votes))
        raise ValueError('融合意见未过半，请展示分歧并由用户指定 --select 或 --parts：'+str(votes))
    return json.loads(winner), votes


def fuse(out: str | Path, *, choice: str = "auto", select: str | None = None,
         parts: dict[str, str] | None = None, resolve: dict[str, str] | None = None) -> dict[str, Any]:
    """读取独立融合角色的意见并审查冲突；整体或按部件，绝不盲叠投影。"""
    out = Path(out)
    plan = _load(out / "任务清单.json")
    proposals = load_proposals(out)
    cfg = plan["settings"]
    if not check_constraints(out)['ok']:
        raise ValueError('设计稿约束未通过，请先修复后再融合')
    if cfg.get('selection') == 'manual' and not select and not parts:
        raise ValueError('manual 模式必须由用户明确选择 select/parts，不能用融合意见代替')
    opinion,votes = _consensus(out,plan,bool(select or parts))
    override = False
    if opinion and not select and not parts:
        choice = opinion.get("choice", "auto")
        select = opinion.get("select")
        parts = opinion.get("parts")
    elif opinion and (choice != "auto" or select or parts):
        override = True
    if parts:
        choice = "parts"
    elif select:
        choice = "whole"
    if choice not in ("auto", "whole", "parts"):
        raise ValueError("choice 必须是 auto/whole/parts")

    conflicts: list[dict] = []
    warnings: list[str] = []
    first_integrator = _members(plan, 'integrator')
    integrator_opinion = first_integrator[0]['opinion_file'] if first_integrator else '融合/融合意见.json'
    if choice == "parts":
        parts = parts or {}
        if not parts:
            raise ValueError("按部件融合需要 parts={slot:role}")
        resolved = dict(resolve or {})
        slots = {slot: resolved.get(slot, role) for slot, role in parts.items()}
        selected = sorted(set(slots.values()))
        for role in selected:
            if role not in proposals or proposals[role].get('kind') != 'draft':
                raise ValueError(f"部件引用了不存在的设计稿 {role}")
        if len({proposals[r].get("data_version") for r in selected}) != 1:
            conflicts.append({"type": "meta", "detail": "所选部件版本不一致"})
        if len({tuple(proposals[r].get("size", ())) for r in selected}) != 1:
            conflicts.append({"type": "meta", "detail": "所选部件尺寸不一致"})
        seen: dict[tuple[int, int, int], tuple[str, str]] = {}
        for role in selected:
            for item in proposals[role].get("blocks", []):
                if not isinstance(item, (list, tuple)) or len(item) != 4:
                    continue
                key = (item[0], item[1], item[2])
                if key in seen and seen[key][1] != item[3]:
                    conflicts.append({"type": "voxel_conflict", "coord": list(key),
                                      "roles": [seen[key][0], role], "states": [seen[key][1], item[3]]})
                else:
                    seen[key] = (role, item[3])
                if len(conflicts) >= 20:
                    break
            if len(conflicts) >= 20:
                break
        if conflicts:
            result = {"schema": SCHEMA_FUSION, "ok": False, "choice": "parts", "slots": slots,
                      "sources": selected, "conflicts": conflicts, "warnings": warnings,
                      "integrator_override": override,
                      "detail": "发现冲突，拒绝盲叠；请调整 parts/resolve 后重跑 fuse"}
            _store(out / "融合方案.json", result)
            return result
        merged = [[*pos, state] for pos, (_, state) in seen.items()]
        if len(merged) > MAX_FUSED_BLOCKS:
            raise ValueError(f"融合体素超过上限 {MAX_FUSED_BLOCKS}")
        frag = dict(proposals[selected[0]]["plan"])
        frag["buildings"] = [b for r in selected for b in proposals[r]["plan"].get("buildings", [])]
        frag["roofs"] = sorted({m for r in selected for m in proposals[r]["plan"].get("roofs", [])})
        for field in ('targets', 'portals', 'candidates', 'used_components'):
            frag[field] = [entry for role in selected for entry in proposals[role]['plan'].get(field, [])]
        frag["revision"] = "按部件融合：" + ", ".join(f"{k}={v}" for k, v in slots.items())
        result = {"schema": SCHEMA_FUSION, "ok": True, "choice": "parts", "slots": slots,
                  "sources": selected, "plan": frag, "blocks": merged,
                  "data_version": plan["data_version"], "size": plan["size"],
                  "design_data_refs": {r: proposals[r]["file"] for r in selected},
                   "integrator_opinion": integrator_opinion if opinion else None,
                  "integrator_override": override,
                  "conflicts": [], "warnings": warnings, "stacking": False}
    else:
        ranked = _rank(proposals, plan)
        if select:
            if select not in ranked:
                raise ValueError(f"select 必须是设计稿角色之一: {ranked}")
            chosen = select
        else:
            chosen = ranked[0] if ranked else ""
        if not chosen:
            raise ValueError("没有可用设计稿")
        d = proposals[chosen]
        _plan_fragment(d)
        grid_from_design(d)
        result = {"schema": SCHEMA_FUSION, "ok": True, "choice": "whole",
                  "source_role": chosen, "sources": [chosen], "ranked": ranked,
                  "select_reason": ("手动指定" if select else
                                    ("独立融合角色意见" if opinion else "客观约束与数据指标排序")),
                  "plan": d["plan"], "blocks": d["blocks"],
                  "data_version": d.get("data_version", plan["data_version"]),
                  "size": d.get("size", plan["size"]),
                  "design_data_refs": {chosen: d["file"]},
                   "integrator_opinion": integrator_opinion if opinion else None,
                  "integrator_override": override,
                  "conflicts": [], "warnings": warnings, "stacking": False}
    result['integrator_votes'] = votes
    if opinion and not override and result.get('source_role'):
        result['select_reason'] = '独立融合意见过半' if len(votes)>1 else '独立融合意见'
    _store(out / "融合方案.json", result)
    return result


# --------------------------------------------------------------------------- 评审与有限返工
def review(out: str | Path, *, rework: bool = False, gate_report: dict | None = None) -> dict[str, Any]:
    """读取成品闸门与独立评审意见；绝不自行假设通过。"""
    out = Path(out)
    plan = _load(out / "任务清单.json")
    cfg = plan["settings"]
    fusion = _load(out / "融合方案.json") if (out / "融合方案.json").is_file() else {}
    comp = _load(out / "方案对比.json") if (out / "方案对比.json").is_file() else {}
    chk = _load(out / "约束检查.json") if (out / "约束检查.json").is_file() else {}
    props = load_proposals(out)
    opinions = list(_opinions(out,plan,'reviewer',SCHEMA_OPINION))
    lites = sorted((out / "成品").glob("*.litematic")) if (out / "成品").is_dir() else []
    lite_sha = _sha256(lites[0]) if len(lites) == 1 else None
    gate_file = out / '成品' / '交付审查报告.json'
    disk_gate = _load(gate_file) if gate_file.is_file() else {}
    if gate_report is None: gate_report = disk_gate
    gate_ok = bool(lite_sha and gate_report.get('ok') is True and disk_gate.get('ok') is True
                   and disk_gate.get('sha256') == lite_sha)
    if plan.get('extended') and plan.get('builders'):
        from studio_run import _gate, _digest
        path=out/'装配方案.json'
        assembled=_load(path) if path.is_file() else {}
        gate_ok = bool(gate_ok and assembled.get('ok') and _gate(out,plan)
                       and assembled.get('fusion_sha256')==_sha256(out/'融合方案.json')
                       and all((out/m['owned_files'][0]).is_file() for m in plan['builders'])
                       and assembled.get('build_sha256')==_digest(out,plan['builders']))
    if plan.get('extended') and 'management' in cfg:
        from studio_run import _digest
        progress=out/'派发进度.json'
        completed=_load(progress).get('checkedPhases',{}) if progress.is_file() else {}
        for phase in cfg['fusionPhases']:
            if phase=='design':continue
            members=[m for group in ('roles','integrators','builders','reviewers')
                     for m in plan[group] if m['stage']==phase]
            if not all((out/m['owned_files'][0]).is_file() for m in members) or completed.get(phase)!=_digest(out,members):
                gate_ok=False
    sheet = out / '方案对比.png'
    sheet_ok = sheet.is_file() and _sha256(sheet) == comp.get('sheet_sha256')
    needs_independent = bool(cfg.get("independent_review"))

    results = []
    opinion_ok = not needs_independent and not opinions
    # 实际核对独立意见里的证据摘要，不接受空口通过
    if needs_independent:
        gate_file = out / "成品" / "交付审查报告.json"
        gate_sha = _sha256(gate_file) if gate_file.is_file() else None
        comp_sha = comp.get("sheet_sha256")
        fus_sha = _sha256(out / "融合方案.json") if (out / "融合方案.json").is_file() else None
        for path, op in opinions:
            ev = (op or {}).get('evidence',{})
            passed = bool(op and isinstance(ev,dict) and op.get('verdict')=='pass' and not op.get('issues')
                          and ev.get('gate_ok') is True and gate_ok and ev.get('gate_sha256')==gate_sha
                          and ev.get('litematic_sha256')==lite_sha and ev.get('comparison_sha256')==comp_sha
                          and fus_sha and ev.get('fusion_sha256')==fus_sha and sheet_ok)
            results.append(dict(file=path,ok=passed,issues=(op or {}).get('issues',[])))
        opinion_ok = bool(results) and all(r['ok'] for r in results)

    checks = [
        {"id": "R1", "name": "角色文件隔离与溯源",
         "ok": any(v['ok'] for v in chk.get('checks', []) if v['name'] == 'file_isolation'),
         "detail": "每个角色独占文件，融合结果记录设计数据引用"},
        {"id": "R2", "name": "无盲叠投影与冲突审查",
         "ok": bool(fusion.get("ok")) and not fusion.get("conflicts") and not fusion.get("stacking", False)
         and any(v['ok'] for v in chk.get('checks', []) if v['name'] == 'no_projection_stacking'),
         "detail": "不合并 .litematic，冲突拒绝覆盖"},
        {"id": "R3", "name": "模式人数与预算符合",
         "ok": bool(chk.get("ok")), "detail": f"mode={cfg.get('mode')}, headcount={cfg.get('headcount')}"},
        {"id": "R4", "name": "统一机位缩略方案比较",
         "ok": sheet_ok and len(comp.get("entries", [])) >= len(plan["roles"]),
         "detail": comp.get("sheet", "方案对比.png")},
        {"id": "R5", "name": "设计数据可用于最终 build",
         "ok": any(v['ok'] for v in chk.get('checks', []) if v['name'] == 'design_data_buildable')
         and isinstance(fusion.get("blocks"), list) and isinstance(fusion.get("plan"), dict),
         "detail": "JSON blocks + 0.8 plan 片段可重建 Grid"},
        {"id": "R6", "name": "0.8+ 交付闸门验收", "ok": gate_ok,
         "detail": "最终成品需由 deliver.py + review_gate.py 出具 PASS 报告"},
        {"id": "R7", "name": "成品后的独立评审意见",
         "ok": opinion_ok,
         "detail": (f"独立验收通过 {sum(r['ok'] for r in results)}/{len(results)}" if needs_independent
                    else "由主管核读 0.8 闸门（无独立评审子智能体）")},
    ]
    issues = [f"{c['id']} {c['name']}" for c in checks if not c["ok"]]
    issues.extend(f"{r['file']}：{str(r['issues'])[:240] if r['issues'] else '意见缺失、未通过或证据不符'}"
                  for r in results if not r['ok'])
    rec_p = out / "评审记录.json"
    history = _load(rec_p) if rec_p.is_file() else []
    if not isinstance(history, list):
        history = []
    retries_used = sum(1 for h in history if h.get("rework_issued"))
    max_retries = int(cfg.get("retries", 0))
    verdict = "pass" if not issues else ("final_fail" if retries_used >= max_retries else "rework")
    rework_issued = bool(rework and issues and retries_used < max_retries)
    calls = []
    if rework_issued:
        retries_used += 1
        targets: dict[str, list[str]] = {}
        for c in checks:
            if not c["ok"] and c["id"] != "R6":
                for r in plan["roles"]:
                    if r["kind"] == "draft":
                        targets.setdefault(r["role"], []).append(f"{c['id']}: {c['detail']}")
        calls = dispatch_calls(plan, stage="rework", rework_issues=targets)
        _store(out / "返工指令.json", {"round": len(history) + 1, "issues": issues, "calls": calls})
    record = {"schema": SCHEMA_REVIEW, "round": len(history) + 1, "verdict": verdict,
              "checks": checks, "issues": issues, "retries_used": retries_used,
              "max_retries": max_retries, "rework_issued": rework_issued,
              "independent_review": needs_independent,
              'review_results': results,
              "review_agent": plan["reviewer"]["agent"] if plan.get("reviewer") else None,
              "tool_calls": calls,
              "proposal_files": {k: v.get("file", "") for k, v in props.items()},
              "fusion_file": "融合方案.json", "gate_report": gate_report}
    _store(out / "评审记录.json", history + [record])
    return record


# --------------------------------------------------------------------------- 实测可演示案例（模拟角色）
def run_demo(out: str | Path, *, gate: bool = True, mode: str = "master",
             choice: str = "auto", select: str | None = None,
             parts: dict[str, str] | None = None) -> dict[str, Any]:
    """真实案例：本地模拟各角色按阶段产出（明确标注），并跑真实 0.8 交付闸门。"""
    import deliver
    import example_house
    from review_gate import run_gate

    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    g, base_plan = example_house.scene()
    blocks = [[x, y, z, g.palette[code]]
              for y in range(g.Y) for x in range(g.X) for z in range(g.Z)
              if (code := int(g.blocks[y, x, z])) != 0]
    size = [g.X, g.Y, g.Z]
    plan = make_plan(base_plan["brief"], out, mode=mode, selection="auto",_legacy_demo=True,
                     data_version=5023, size=size, camera=_camera_from(size))
    plan["simulated_roles"] = True
    for r in plan["roles"] + [x for x in (plan.get("integrator"), plan.get("reviewer")) if x]:
        for f in r.get("owned_files", []):
            p = out / f
            p.parent.mkdir(parents=True, exist_ok=True)
            if f.endswith(".md") or f.endswith(".py"):
                p.write_text(f"# simulated {r['role']}\n{r.get('task', r.get('description', ''))}\n",
                             encoding="utf-8")
    _store(out / "任务清单.json", plan)
    _store(out / "派发指令.json", staged_dispatch(plan))

    def is_state(state: str, base: str) -> bool:
        return state == base or state.endswith(":" + base)

    def variant(role: str, transform=None):
        bs = [list(b) for b in blocks]
        if transform:
            bs = transform(bs)
        return {"schema": SCHEMA_PROPOSAL, "role": role, "kind": "draft", "slot": "whole",
                "direction": {"architect": "经典山墙橡木", "facade": "云杉立面变体",
                              "interior": "桦木室内变体", "landscape": "庭院照明变体"}.get(role, role),
                "direction_ascii": role, "simulated": True,
                "data_version": 5023, "size": size, "plan": base_plan, "blocks": bs,
                "warnings": [],
                "files_written": [f"proposals/{role}.json", f"roles/{role}.md",
                                  f"sketches/{role}_sketch.py"]}

    def facade_tweak(bs):
        for b in bs:
            if is_state(b[3], "oak_planks") and 5 <= b[1] <= 14 and b[2] in (9, 23):
                b[3] = "minecraft:spruce_planks"
        return bs

    def interior_tweak(bs):
        for b in bs:
            if is_state(b[3], "oak_planks") and b[1] == 4 and 8 <= b[0] <= 24 and 10 <= b[2] <= 22:
                b[3] = "minecraft:birch_planks"
        occupied = {(b[0], b[1], b[2]) for b in bs}
        for x in (12, 19):
            for y, state in ((4, "minecraft:stone_bricks"), (5, "minecraft:stone_bricks"),
                             (6, "minecraft:lantern[hanging=false,waterlogged=false]")):
                if (x, y, 6) not in occupied:
                    bs.append([x, y, 6, state])
        return bs

    def landscape_tweak(bs):
        occupied = {(b[0], b[1], b[2]) for b in bs}
        for x in (10, 22):
            for y, state in ((4, "minecraft:stone_bricks"), (5, "minecraft:moss_block")):
                if (x, y, 6) not in occupied:
                    bs.append([x, y, 6, state])
        return bs

    transforms = {"architect": None, "facade": facade_tweak,
                  "interior": interior_tweak, "landscape": landscape_tweak}
    drafts = {}
    for r in (r for r in plan['roles'] if r['kind'] == 'draft'):
        role = r["role"]
        drafts[role] = variant(role, transforms.get(role))
        _store(out / "proposals" / f"{role}.json", drafts[role])
    for r in plan["roles"]:
        if r["kind"] == "short":
            _store(out / "proposals" / f"{r['role']}.json",
                   {"schema": SCHEMA_PROPOSAL, "role": r["role"], "kind": "short",
                    "slot": r["slot"], "direction": r["direction"], "simulated": True,
                    "data_version": 5023, "size": size, "notes": "短任务：约束与机位核查，无几何。",
                    "files_written": [f"proposals/{r['role']}.json", f"roles/{r['role']}.md"]})

    comp = render_comparison(out)
    chk = check_constraints(out)
    # 模拟 integrate 阶段：独立融合角色读取同机位对比与约束结果后给出意见
    if plan.get("integrator"):
        op_choice = "whole" if select else ("parts" if parts else "auto")
        _store(out / "融合" / "融合意见.json",
               {"schema": SCHEMA_INTEGRATOR, "simulated": True,
                "choice": op_choice, "select": select, "parts": parts,
                "rationale": "依据 方案对比.png 与 约束检查.json 客观异常数选择，无自评分",
                "conflicts": [], "files_written": ["融合/融合意见.json"]})
    fusion = fuse(out, choice=choice, select=select, parts=parts)
    gate_report = None
    if gate and fusion.get("ok"):
        with contextlib.redirect_stdout(io.StringIO()):
            fg = grid_from_design(fusion)
            ok = deliver.deliver(fg, fusion["plan"], out / "成品", "示例", 5023)
            lite = next((out / "成品").glob("*.litematic"))
            gate_report = run_gate(lite, audit_path=out / "成品" / "审计报告.json",
                                   out=out / "成品" / "交付审查报告.json", quiet=True)
        gate_report = dict(gate_report, delivered=bool(ok))
        _store(out / "成品" / "融合来源.json",
               {"fusion_file": "融合方案.json", "fusion_sha256": _sha256(out / "融合方案.json"),
                "choice": fusion["choice"], "sources": fusion["sources"],
                "source_role": fusion.get("source_role"),
                "litematic": lite.name, "litematic_sha256": _sha256(lite)})
        # 模拟 review 阶段：成品出来后读取闸门与摘要写出独立意见
        if plan.get("reviewer"):
            gate_file = out / "成品" / "交付审查报告.json"
            _store(out / "评审" / "独立意见.json",
                   {"schema": SCHEMA_OPINION, "simulated": True,
                    "verdict": "pass" if gate_report.get("ok") else "rework",
                    "evidence": {"gate_ok": gate_report.get("ok"),
                                 "gate_sha256": _sha256(gate_file) if gate_file.is_file() else None,
                                 "litematic_sha256": _sha256(lite),
                                 "comparison_sha256": comp.get("sheet_sha256"),
                                 "fusion_sha256": _sha256(out / "融合方案.json")},
                    "issues": [] if gate_report.get("ok") else ["0.8 闸门未通过"],
                    "notes": "模拟角色已读取成品闸门、预览与对比证据",
                    "files_written": ["评审/独立意见.json"]})
    rev = review(out, rework=False, gate_report=gate_report)
    result = {"ok": bool(chk["ok"] and fusion["ok"] and comp["sheet_sha256"]
                         and (gate_report is None or gate_report.get("ok"))
                         and rev["verdict"] == "pass"),
              "simulated_roles": True,
              "note": "demo 由本地脚本模拟角色分阶段产出，非真实 LLM subagent 返回",
              "out": str(out), "mode": mode, "headcount": plan["settings"]["headcount"],
              "subagents": plan["settings"]["subagents"],
              "drafts": sorted(drafts), "selected": fusion.get("source_role"),
              "fusion_choice": fusion["choice"], "fusion_sources": fusion["sources"],
              "comparison": comp["sheet"], "constraints_ok": chk["ok"],
              "fusion_ok": fusion["ok"], "review_verdict": rev["verdict"],
              "gate_ok": gate_report.get("ok") if gate_report else None,
              "blocks": len(fusion.get("blocks", []))}
    _store(out / "演示结果.json", result)
    return result


# --------------------------------------------------------------------------- CLI（输出简短）
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MC studio 轻量化并行方案协议 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", required=True)

    p = sub.add_parser("plan", parents=[common])
    p.add_argument("--brief", required=True)
    p.add_argument("--mode", choices=[*MODES, "custom", "smart", "ask"])
    p.add_argument("--reuse", choices=REUSES)
    p.add_argument("--selection", choices=SELECTIONS)
    p.add_argument("--solo", action="store_true", help="等价 energy，总人数 1，无子智能体")
    p.add_argument("--max-agents", type=int, help="自定义同时工作上限（含主管，1–128），仍受宿主容量限制")
    p.add_argument('--models',type=Path,help='当前 mc_studio models 授权目录')
    p.add_argument('--routing',type=Path,help='项目选模建议：reason、roleModels、seatModels')
    p.add_argument('--draft-focus',choices=('auto','massing','layout','detail'),default='auto',help='主管按本轮设计目的决定，不向用户询问')
    p.add_argument("--variants", type=int)
    p.add_argument("--retries", type=int)
    p.add_argument("--data-version", type=int, required=True, help="必须显式输入已核对的 DataVersion")
    p.add_argument("--size", required=True, help="必须显式输入 X,Y,Z")
    p.add_argument("--settings-file", help="UI settings JSON 文件")
    p.add_argument('--studio', action='store_true', help='读取工坊默认选项，不导出远端地址')
    p.add_argument("--settings-json", help="UI settings JSON 内联（兼容别名）")

    roster_cmd = sub.add_parser('roster', parents=[common])
    roster_cmd.add_argument('--confirmed', metavar='DIGEST', help='仅在用户明确批准已展示的名单后登记该计划摘要')
    roster_cmd.add_argument('--accept-lead',action='store_true',help='仅在用户明确接受主管承担全部缺岗时登记')
    d = sub.add_parser("dispatch", parents=[common])
    d.add_argument("--stage", default="all", choices=["all", "design", "integrate", "review"])
    d.add_argument("--emit", action="store_true")

    sub.add_parser("preview", parents=[common])
    sub.add_parser("check", parents=[common])
    f = sub.add_parser("fuse", parents=[common])
    f.add_argument("--choice", default="auto", choices=["auto", "whole", "parts"])
    f.add_argument("--select")
    f.add_argument("--parts")
    f.add_argument("--resolve")
    r = sub.add_parser("review", parents=[common])
    r.add_argument("--rework", action="store_true")
    demo = sub.add_parser("demo", parents=[common])
    demo.add_argument("--no-gate", action="store_true")
    demo.add_argument("--mode", default="master")
    demo.add_argument("--choice", default="auto", choices=["auto", "whole", "parts"])
    demo.add_argument("--select")
    demo.add_argument("--parts")

    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    short = lambda obj: print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    if args.cmd == "plan":
        overrides = {k: getattr(args, k) for k in ("max_agents", "variants", "retries")
                     if getattr(args, k) is not None}
        if "max_agents" in overrides:
            overrides["maxAgents"] = overrides.pop("max_agents")
        explicit_mode = None if args.mode == "ask" else args.mode
        settings = None
        if args.settings_file:
            settings = _load(Path(args.settings_file))
        elif args.settings_json:
            text = args.settings_json
            settings = json.loads(text)
        elif args.studio:
            from studio import Studio
            settings = Studio().execute('defaults', {})
            if 'projectLimit' in settings:
                overrides.setdefault('projectLimit', settings['projectLimit'])
        settings = settings or {}
        overrides['draftFocus']=args.draft_focus
        if args.max_agents is not None:overrides['parallelMode']='custom'
        tier=explicit_mode or settings.get('mode')
        if not args.solo and tier in tiers.TIERS:
            source={**settings,**overrides}
            if 'modelPolicy' not in source:source['modelPolicy']='default'
            allocation,_=tiers.allocation(tier,source)
            settings=routes.apply(source,allocation,args.models,args.routing)
        elif args.routing is not None:
            raise ValueError('自定义与智能团队请用 studio_manager.py propose --routing')
        if not args.solo and (explicit_mode or settings.get('mode'))=='custom' and settings.get('management',{}).get('mode') in ('auto','assisted'):
            raise ValueError('主管组队或辅助模式需先运行 studio_manager.py propose，不能跳过组队确认')
        size = tuple(int(v.strip()) for v in args.size.replace("x", ",").split(","))
        plan = make_plan(args.brief, out, mode=args.mode or 'ask', reuse=args.reuse or settings.get('reuse','mixed'),
                         selection=args.selection or settings.get('selection','auto'), solo=args.solo, settings=settings,
                         explicit_mode=explicit_mode, data_version=args.data_version,
                         size=size, **overrides)
        if plan.get('extended') and 'modelPolicy' in plan['settings']:
            for stage in EXTENDED_STAGES:routes.validate_calls(dispatch_calls(plan,stage=stage),args.models)
        _store(out / "任务清单.json", plan)
        _store(out / "派发指令.json", staged_dispatch(plan))
        short({"headcount": plan["settings"]["headcount"],
               'construction':len(plan.get('builders',[])),
               "subagents": plan["settings"]["subagents"],
               "stage_order": plan["stage_order"], "downgraded": plan["settings"]["downgraded"]})
        return 0
    if args.cmd == 'roster':
        short(roster(out, _load(out / '任务清单.json'), args.confirmed,accept_lead=args.accept_lead))
        return 0
    if args.cmd == "dispatch":
        plan = _load(out / "任务清单.json")
        if args.emit and not plan.get('extended'):
            listing = roster(out, plan)
            if listing['status'] not in ('confirmed','solo'):
                short(listing)
                return 0
        data = staged_dispatch(plan)
        _store(out / "派发指令.json", data)
        if plan.get('extended'):
            hint = {"planned": True, "runner": "studio_run.py next",
                    "hint": "扩展团队分阶段分批派发请使用 studio_run.py next，本命令仅写入计划，不直接派发全部调用",
                    "stage_order": plan['stage_order'], "batchCount": data['batchCount'],
                    "stages": {s: len(data['stages'][s]) for s in EXTENDED_STAGES}}
            print(json.dumps(hint, ensure_ascii=False, indent=2 if args.emit else None))
            return 0
        if args.emit:
            if (out/'总体规划.json').is_file():
                from studio_zones import augment
                for stage,calls in data['stages'].items():
                    data['stages'][stage]=[augment(out,plan,c) for c in calls]
            print(json.dumps(data["stages"].get(args.stage, data["stages"]) if args.stage != "all"
                             else data, ensure_ascii=False, indent=2))
        else:
            short({"stage": args.stage,
                   "calls": len(data["stages"].get(args.stage, [])) if args.stage != "all"
                   else sum(len(v) for v in data["stages"].values())})
        return 0
    if args.cmd == "preview":
        res = render_comparison(out)
        short({"sheet": res["sheet"], "drafts": len([e for e in res["entries"] if e["kind"] == "draft"])})
        return 0
    if args.cmd == "check":
        res = check_constraints(out)
        short({"ok": res["ok"], "errors": res["errors"][:3]})
        return 0 if res["ok"] else 1
    if args.cmd == "fuse":
        res = fuse(out, choice=args.choice, select=args.select,
                   parts=json.loads(args.parts) if args.parts else None,
                   resolve=json.loads(args.resolve) if args.resolve else None)
        short({"ok": res["ok"], "choice": res["choice"], "sources": res.get("sources", []),
               "conflicts": len(res.get("conflicts", []))})
        return 0 if res["ok"] else 1
    if args.cmd == "review":
        rec = review(out, rework=args.rework)
        short({"verdict": rec["verdict"], "retries": rec["retries_used"], "issues": rec["issues"][:3]})
        return 0 if rec["verdict"] == "pass" else 1
    if args.cmd == "demo":
        res = run_demo(out, gate=not args.no_gate, mode=args.mode, choice=args.choice,
                       select=args.select, parts=json.loads(args.parts) if args.parts else None)
        short({"ok": res["ok"], "simulated_roles": True, "headcount": res["headcount"],
               "selected": res["selected"], "gate_ok": res["gate_ok"], "verdict": res["review_verdict"]})
        print("DEMO OK" if res["ok"] else "DEMO FAILED")
        if res["gate_ok"]:
            print("REVIEW GATE PASS")
        return 0 if res["ok"] else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
