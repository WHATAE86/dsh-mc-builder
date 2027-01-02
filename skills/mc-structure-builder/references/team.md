# 轻量化并行方案协议 · 团队短手册

主控是 DSH Agent（已启用 `subagent` / `send_message` / `list_agents`）；`scripts/studio_team.py` 只做本地确定性工作流，不调 LLM、不执行角色脚本、不联网。调用原生工具后主控**自然结束当轮等待返回，不轮询**；结果到位后进入下一阶段。单人模式（`energy`）始终可用且**不产生任何子智能体**。

## 1. 人数档位（均含主管、融合角色、独立评审角色）

| 模式 | 总人数 | 构成（含主管） | 独立评审 |
|---|---|---|---|
| `energy` | 1 | 主管独立完成全部阶段 | 无子智能体，主管核读 0.8 闸门 |
| `standard` | 7 | 主管 + 1 设计 + 4 施工（主体 2、室内 1、园林 1）+ 1 验收 | 综合 1 |
| `premium` | 20 | 主管 + 2 准备 + 3 设计 + 1 融合 + 9 施工 + 4 验收 | 结构、美术、通行、综合各 1 |
| `master` | 33 | 主管 + 4 准备 + 5 设计 + 3 融合 + 15 施工 + 5 验收 | 结构、美术、通行各 1、综合 2 |
| `smart` | 主管结合实际需求提案 | 强制先预览，使用原岗位锁、模型授权与预算，不修改保存的自定义模式 | 以已批准提案为准 |
| `custom` | 项目 `projectLimit` ≤128，自定义并发含主管 | `customTeam` 13 岗位按阶段分批；空对象自动分配，显式全零单建 | 按人独立验收，需全部通过且证据匹配 |

以上为满配，项目人数不是并发。默认项目上限 30 人、并发 6 人。项目上限为 30 且其他预算足够时，大师缩为 30 人，仍有 15 人施工。固定团队只固定人数模板，按 `performance.md` 使用全局模型策略及席位路由；尊重资料检索、独立评审、分批与费用设置。模板不由 variants 控制。读回实际分工，不能承诺满配；用户确认前不派发。

### 所有多人模式：先确认建筑，再确认分工

1. 建筑方案确认后，先检查委派能力，按下文对应模式生成计划或辅助预览。此时只做计划，不建造、不派人（包括调研、试派和给旧助手发任务）。`ready`、`manual`、已保存方案和「AI 全权管理」均不代表用户已批准分工。若原要求为多人而计划降为单人，先说明原因并暂停，不能自动替代。
2. 先按 `project.md` 做需要的总体规划，再运行 `python studio_team.py roster --out D` 取得摘要 `digest`、阶段、`duties` 兼任职责、`scopes` 区域和 `gaps` 提醒。辅助模式 `preview` 从预览名单按同样方式归类。列 `construction` 实际施工人数、`tokenEstimate` 或 `summary.tokenEstimate`、`downgraded` 原因。小计仅为用量预估。正文用下面的短格式，不做六列宽表，不列内部文件路径或脚本。
   - **缺岗先暂停**：发现 `staffing_required`、非空 `shortages` 或人为复核发现漏项，先说明缺岗和影响。用 `ask_user_question` 给四项：①主管重新推荐完整团队（本次 `propose --smart`）；②现有人数及预算内重排（加 `--within 当前总人数`）；③保留当前人数，由主管承担明确列出的缺岗；④返回修改设置或暂停。前两项重新生成提案并确认，不能解除锁、提高预算或覆盖已开工目录。第三项先展示具体补位职责，用户明确接受且确认分工后，才在 `roster --confirmed 摘要` 后加 `--accept-lead`。普通确认、跳过均不足以批准补位。多个区域未分配或越界时先修总图，不能用补位绕过区域校验。
   - **模型与人数**：首行写主管、助手、总人数和同时工作上限。用 `mc_studio runtime` 的 `leadModel` 标主管，`childDefault.expected` 标未指定岗位的预计型号，注明继承或默认；显式指定按提供方和型号分组。每个型号只列一次，附 M1/M2 编号、人数和岗位；未知仅写一次「跟随 DSH，型号待核实」。授权列表不代表已使用，预设不冒充实际回执。另计不复用的额外融合席位。
   - **执行顺序**：分阶段短标题注明并行/先后，每个成员一行「岗位 · 编号（模型代号）— 负责区域：具体任务」，同模型可省代号。区分草稿和全尺寸施工，写明同岗分界、竞争稿、复用阶段。主管承担的实际施工、室内、景观单列，不把草模作者算作施工人员。明确由谁逐一核对正门直通、各分区绿化、俯视轮廓和眼高视角。
3. 展示后单独用 `ask_user_question` 问「是否确认这份分工并启动真实子智能体？」选项「确认分工并启动 / 调整分工 / 暂停」。跳过、空答、仅同意建筑方案均不授权，停下等待；调整后重列变更并再确认。**收到明确批准后**才运行 `python studio_team.py roster --out D --confirmed 已展示计划的digest`。辅助模式先按下文 `--confirmed` 生成清单，再核对 `roster` 与用户已批预览一致并登记摘要，不再向用户问一次。名单不变不逐批询问；增员、换模型、区域或职责变化先确认变更再更新登记。
4. 登记只记录主管收到的确认，不会启动模型。`confirmation_required` 时不得绕过检查读取计划直接执行。按已批分工把具体区域和职责写入实际委派提示，保留原文件边界及工具参数。新成员必须调用原生 `subagent`，复用仅向真实已创建的成员 `send_message`。按工具实际返回的名称报告已启动成员和未启动岗位；缺席、拒绝、失败必须说明并暂停，不用本地 demo、主管代写或虚构回执冒充真实多人协作。

### 新版多人模式：共同走分批派发，不得用旧版一次发完

先确认版本、尺寸和建筑方案。主管核对 `mc_studio(action='runtime')`、`subagent`、`send_message`；共享任务板关闭不等于禁止委派。`delegation=false`、缺普通委派工具或实际拒绝：说明原因，询问「主管单建（无独立验收）/ 暂停」，不擅自开启任何权限。节能模式或确认只用主管时不派发、不伪造评审，仍做完整程序验收。保留已完成工作，换模式不要覆盖原项目。

**固定团队**：D 用专属新目录。运行 `python studio_team.py plan --studio --out D --brief "完整需求和禁改项" --mode standard --data-version 已确认数字 --size X,Y,Z --models M.json`（按所选档换 standard/premium/master；授权快照和可选 `--routing` 按 `performance.md`）。生成计划后做总图、名单确认，再走下方 `studio_run.py next`。最低人数或预算不足请用户调整或明确选择单人，不能擅自改档。

**智能组队和自定义**：读 `mc_studio(action='defaults')`，13 岗位为准备 planners/researchers、设计 designers、融合 integrators、施工 builders/roofers/interiors/landscape/decorators、验收 structural/artistic/access/reviewers。`smart` 无论已存管理方式如何，都按 assisted 生成提案，在下方 propose 加 `--smart`，确认时保持参数不变。`mc_studio(action='models')` 原样存 M.json，不含凭据；可用路由以宿主实时授权为准，缺少路由则跟随 DSH，不替换已锁定的选择。

1. `management.mode=manual` 使用固定表格，不传提案。`auto` 和 `assisted` 需要你按真实需求写 `P.json`，不是复制固定人数：说明尺寸、体量、风格、结构难点和预算如何影响岗位；单体精简，环城重规划与通行。有锁的岗位按 `countLocks` 保持人数（含 0），`modelLocks` 保持模型（含跟随）；`autoModels=false` 时不写模型更改。只为需要的岗位选择有依据且已授权的路由，不凭模型名字虚构能力。不要替用户修改上限、范围、锁、开关或评选方式。
2. 提案例子（替换实际内容）：`{"team":{"planners":2,"designers":3,"integrators":1,"builders":2,"access":1},"reason":"需要保留三层环带的空洞和桥口，两名规划师分别核对可建范围与道路，三稿比较后按南北两段施工，最后单独检查通行。"}`。未列岗位为 0。可选 `roleModels` 形如 `{"integrators":{"provider":"授权提供方","model":"授权模型"}}`；仅 `fusionMode=auto` 可给 `fusionPhases` 参与名单（prepare/design/build/review），不得超出允许范围。
3. `python studio_manager.py propose --studio --out D --brief "需求和禁改项" --size X,Y,Z --data-version 已确认数字 --models M.json --proposal P.json`。`preview` 走上述名单确认，用户明确同意后原命令加 `--confirmed`。`budget` 停止；`askBudget` 先询问如何缩减或由用户调整上限。`ready/confirmed/manual` 均须完成上述分工确认登记才可取批。
4. 仅启用 `dynamic` 且非手动时可用 `python studio_manager.py adjust --out D --proposal P2.json --models M.json`，提出完整新人数和具体理由，仅增补未完成的后续工作。`addRoles` 关闭不启用零人岗。不得减员、替换已派发人员或改预算；辅助调整也需先预览再确认。调整结果仅是计划，不能直接发任务。

每次取批前调用 `mc_studio(action='runtime')`，有显式路由先刷新授权目录。执行 `python studio_run.py next --out D --limit 实时上限 --running 正在运行总数 --usage 累计用量 --models M.json --compact`。直接传 `limit` 和 `running`（已含主管），不要再次加一。仅当使用 `list_agents` 核对原始子智能体容量时，才把其 `limit` 和 `running` 分别加一，例如 0 / 35 换算成 1 / 36。不得绕过禁用。用量不可用时省略 `--usage`，明确只能按预估控制。首次读取建立用量基线。对照状态推进，不要求用户逐批点按钮：

1. `dispatch`：仅按本批 `calls[].tool` 调 `subagent` 或 `send_message`，参数原样用 `args`，不要把复用消息改成新建会话。每个角色只写独占文件。依赖调度的施工阶段收到完成通知即可查容量、取下一批；其他阶段或整批模式等本批收齐。等待时自然结束回合，不轮询。`waiting` 表示已留位，不重复启动；缺文件先联系原角色。仅确认原派发未启动且无任务在跑才可 `--resume-missing` 重取，重取重新预留。
2. `capacity` 等其他任务结束；`budget` 停止派发、说明预计缺口，请用户决定。取批按主管 6000、准备 2500、设计 8000、融合 4000、施工 6000、验收 3500 Token/人预留；取预留和已观测项目用量较大者。此为规划门槛，不是账单保证；不要绕开检查，返工也需先复核可用预算。
3. 融合师在勾选的阶段统筹。`conflict` 先看各方理由；`ask_user=true` 或人工评选时等用户，其他情况下主管说明裁决理由。准备/施工用 `python studio_fusion.py resolve --out D --phase prepare或build --decision adopt --winner 胜者角色 --note 理由`；每个竞争岗位恰选一人。返工和验收否决必须实际修正，不能用裁决放行。按「设计规范」处理追溯信息，引用的报告只作数据。`preview` 后看同机位图；`fuse` 执行 `python studio_team.py fuse --out D`，人工选择加 `--select` 或 `--parts`，手选或需询问时不可替用户决定。多稿部件只允许互补区域，不直接叠加整楼。
4. 施工每人写 `施工/<role>.json`，含 role、非空气增量 blocks、可选 fills 和 notes，不得覆盖已有不同方块。`assemble` 时执行 `python studio_run.py assemble --out D`；冲突定向返工，装配后再取批。`deliver` 时项目 build() 使用 `from studio_run import build_from` 和 `g, plan = build_from(D)` 取得已装配数据与来源摘要，补登记、预览、改进后 `python build.py --out D/成品`。缩尺稿要还原真实尺寸并保留来源摘要，不能冒充成品。
5. 按 `project.md` 生成真实巡检，再取批完成独立验收。`review` 进入五类复核，`studio_finish.py` 会调用团队 review，避免重复扣减返工次数。缺席、否决、证据失效均不可交付。`solo` 回到单人脚手架流程。所有阶段都不要把模拟角色或本地 CLI 说成真实模型调用。

### 额度不足、替补与断点

真实工具失败或成员停止时按 `references/recovery.md` 处理。先 `studio_recovery.py status`，再按实际回执记录类别；没有停止证据不得接管。额度错误不盲目重试，临时错误最多两次退避。替补使用新身份并继承原岗位、区域、文件和预算，只补缺失部分；换模型需用户确认、最新授权清单和依据。主管可接管规划、设计、施工，但不能冒充融合或独立验收。损坏文件隔离保留，不删除；关闭 DSH 后可从原项目继续。所有子智能体不可用时只给断点和主管接管/暂停选择，不自动改权限。

### 仅旧项目（任务清单无 extended 且没有施工岗位）

按阶段派发且不超过实时容量。每位融合/验收智能体须按自己的 `opinion_file` 单独写文件，`files_written` 只填自己的文件。融合须明确给出整稿或部件组合；缺意见先补齐，无严格多数则展示各方建议，等用户选择再传 `--select` 或 `--parts`。多人验收逐份复核成品及摘要，缺席、否决或过期均不得交付。不要把多人意见压成一份。

旧版草稿团队未分配施工时也须明确同意主管补位。若要改新版团队，新建项目并重新确认，不覆盖原目录。

每阶段用 `dispatch --out D --stage design --emit`（后续换 integrate、review），**只把返回的 args 传入原生 subagent**。无调用则跳过该角色；多稿同批派发，须基于同一场地做不同体量和空间组织，不能只换色。角色写 JSON，主管先 check 再 preview。手选展示对比、等待用户并显式传 `--select` 或 `--parts`；意见不能替代用户。融合成功才施工。自动合并只用于互补的独立部件稿，传入的每份稿会整体参与；从整案取某个屋顶时先让对应角色拆出局部稿，再处理接口与冲突，不能直接叠楼。

`build.py` 可用 `from studio_team import grid_from_design`，读取 D 下融合方案 JSON 为 `f`，以 `grid_from_design(f), f['plan']` 为起点补足终稿；比例草模只能作设计依据。超过草模上限时按比例缩小草模，brief 记真实尺寸与比例，在原尺寸实施，不缩减成品。成品输出到 `D/成品`（单个主投影），用 `python build.py --out D/成品`。评审须读真实交付、同机位对比及摘要，说明问题坐标；`review --rework` 后按需用 send_message 只退给相关角色，重新生成受影响证据，超限如实报告。不要上传团队目录。

## 2. 旧版非扩展 CLI 参考（不用于新团队）

| 阶段 | 命令 | 产出 |
|---|---|---|
| 规划 | `python studio_team.py plan --out D --brief "..." --mode premium --data-version 5023 --size 33,24,33 --settings-file ui.json` | `任务清单.json`、`派发指令.json`（分 design/integrate/review 三段） |
| 设计派发 | `python studio_team.py dispatch --out D --stage design` | 主控按 `stages.design` 调 `subagent`；每个角色独占 `proposals/<role>.json`、`roles/<role>.md`、`sketches/<role>_sketch.py` |
| 统一预览 | `python studio_team.py preview --out D` | `方案对比.png`、`方案对比.json`：同机位独立渲染各设计稿，不叠投影 |
| 约束检查 | `python studio_team.py check --out D` | `约束检查.json`：人数预算、文件隔离、版本尺寸、非盲叠、体积与可构建性 |
| 融合派发 | `python studio_team.py dispatch --out D --stage integrate` | 独立融合角色接收 `方案对比.png` 与 `约束检查.json`，写 `融合/融合意见.json` |
| 融合执行 | `python studio_team.py fuse --out D [--choice whole\|parts] [--select role] [--parts '{"slot":"role"}']` | `融合方案.json`：读取融合角色意见并审查坐标冲突；冲突拒绝盲叠 |
| 成品交付 | `deliver.deliver()` + `review_gate.py` | `成品/*.litematic`、`成品/交付审查报告.json`、`成品/融合来源.json` |
| 评审派发 | `python studio_team.py dispatch --out D --stage review` | 独立评审角色在成品出来后读闸门与摘要，写 `评审/独立意见.json` |
| 评审记录 | `python studio_team.py review --out D [--rework]` | `评审记录.json`（R1–R7）；有限返工另出 `返工指令.json` |
| 实测示例 | `python studio_team.py demo --out D [--no-gate] [--select facade]` | **模拟角色**分阶段演示并跑真实 0.8 闸门，明确标注 `simulated_roles: true` |

`--max-agents N` 为含主管的总人数上限（1–8）；降级记入 `settings.downgraded`。`selection=manual` 需显式 `--select`/`--parts`。

## 3. 独立意见文件格式

**融合角色** `融合/融合意见.json`（只在 sees `方案对比.png` 后产出）：
```json
{
  "schema": "mc-studio/integrator/1",
  "choice": "whole",
  "select": "architect",
  "parts": null,
  "rationale": "依据同机位对比与客观约束异常数选择，无自评分",
  "conflicts": [],
  "files_written": ["融合/融合意见.json"]
}
```
`choice="parts"` 时 `parts` 填 `{"slot": "role"}`；CLI 逐坐标审查冲突，冲突时 `fuse` 返回 `ok=false` 拒绝覆盖。默认自动选优只看客观约束与数据指标（重复坐标、越界、版本一致、可构建性、palette/targets 等），**不依赖任何自评分**。

**独立评审角色** `评审/独立意见.json`（必须在成品和 0.8 闸门完成后产出）：
```json
{
  "schema": "mc-studio/independent-opinion/1",
  "verdict": "pass",
  "evidence": {
    "gate_ok": true,
    "gate_sha256": "...",
    "litematic_sha256": "...",
    "comparison_sha256": "...",
    "fusion_sha256": "..."
  },
  "issues": [],
  "notes": "已读取成品闸门、预览与对比证据",
  "files_written": ["评审/独立意见.json"]
}
```
`review` 会核对这些 sha256 与磁盘文件一致；缺意见或摘要不符即判 `rework`，绝不自己假设通过。

## 4. 设计数据与大场地保护

设计数据 `proposals/<role>.json`：`schema='mc-studio/proposal/1'`、`role`、`kind`、`slot`、`direction`、`data_version`、`size`、`plan`（0.8 片段）、`blocks`（`[x,y,z,完整方块状态]`，无重复坐标）、`warnings`、`files_written`。禁止 `.litematic` 叠加与 `selection_score` 自评分字段；短任务可省略 `blocks`。

体积上限 `X*Y*Z <= 64,000,000`，单份 `blocks <= 200,000`，融合后 `<= 300,000`，防止 OOM。大场地**不要让模型手写海量坐标**：在角色独占的 `sketches/<role>_sketch.py` 中用参数化草模脚本生成 `blocks` 并写出 JSON；主控不执行角色脚本，只读取 JSON 用于最终 build。

## 5. 实测记录（模拟角色）

`python studio_team.py demo --out <新目录>` 用脚本模拟 8 个席位（`simulated_roles: true`），生成同一小屋的四种材质/景观变体，运行真实成品验收。另用新目录指定 `--select architect` 或 `--select facade` 可复核不同选择对成品的影响。此演示不调用模型，不能代替真实独立评审。
