# 轻量化并行方案协议 · 团队短手册

主控是 DSH Agent（已启用 `subagent` / `send_message` / `list_agents`）；`scripts/studio_team.py` 只做本地确定性工作流，不调 LLM、不执行角色脚本、不联网。调用原生工具后主控**自然结束当轮等待返回，不轮询**；结果到位后进入下一阶段。单人模式（`energy`）始终可用且**不产生任何子智能体**。

## 1. 人数档位（均含主管、融合角色、独立评审角色）

| 模式 | 总人数 | 构成（含主管） | 独立评审 |
|---|---|---|---|
| `energy` | 1 | 主管独立完成全部阶段 | 无子智能体，主管核读 0.8 闸门 |
| `standard` | 3 | 主管 + 1 设计稿 + 1 独立评审 | 默认独立验收，无额外融合角色 |
| `premium` | 6 | 主管 + 1 短任务 + 2 设计稿 + 1 独立融合 + 1 独立评审 | 有，成品后读取意见 |
| `master` | 8 | 主管 + 1 短任务 + 4 设计稿 + 1 独立融合 + 1 独立评审 | 有，成品后读取意见 |
| `custom` | 合计不超过 `maxAgents`（≤8） | 按 `customTeam` 明确分配；空对象沿用自动分配 | 0–3，全部通过且证据匹配才接受 |

自定义示例：`customTeam={"planners":0,"designers":2,"integrators":2,"reviewers":1}`，含 1 名主管共 6 人。规划 0–1，设计 0–4，融合及验收各 0–3。有团队时至少 1 设计；独立融合需 2 稿以上。全零只由主管建造。显式分工优先于常规 `variants` 和 `independentReview`，不要再传冲突的 `--variants`；超预算先让用户调整，不擅自缩减。

逐阶段派发该阶段**全部** `args`。多人时每位融合/验收智能体须按自己的 `opinion_file` 单独写文件，第二、三份文件名分别加 `-2`、`-3` 后缀，`files_written` 只填自己的文件。融合须明确给出整稿或部件组合；缺意见先补齐，无严格多数则展示各方建议，等用户选择再传 `--select` 或 `--parts`。多人验收逐份复核成品及摘要，缺席、否决或过期均不得交付。不要把多人意见压成一份。

表中为档位示例。真实任务先运行 `python studio_team.py plan --studio --out D --brief "已确认需求和禁改项" --mode premium --data-version 5023 --size 33,24,33`（替换示例值，用新目录）。`--studio` 读取工坊，或用 `--settings-file` 传入设置。`ask` 必须先问；`--mode`、`--reuse`、`--selection`、`--max-agents`、`--variants`、`--retries` 可按本次回答覆盖，人数含主管。工坊初始上限6人、3稿；大师满配需8人4稿，人数不足时告知实际组合。总数1则不走协作流程。时间和 Token 是规划目标，不是计费上限。

每阶段用 `dispatch --out D --stage design --emit`（后续换 integrate、review），**只把返回的 args 传入原生 subagent**。无调用则跳过该角色；多稿同批派发，须基于同一场地做不同体量和空间组织，不能只换色。角色写 JSON，主管先 check 再 preview。手选展示对比、等待用户并显式传 `--select` 或 `--parts`；意见不能替代用户。融合成功才施工。自动合并只用于互补的独立部件稿，传入的每份稿会整体参与；从整案取某个屋顶时先让对应角色拆出局部稿，再处理接口与冲突，不能直接叠楼。

`build.py` 可用 `from studio_team import grid_from_design`，读取 D 下融合方案 JSON 为 `f`，以 `grid_from_design(f), f['plan']` 为起点补足终稿；比例草模只能作设计依据。超过草模上限时按比例缩小草模，brief 记真实尺寸与比例，在原尺寸实施，不缩减成品。成品输出到 `D/成品`（单个主投影），用 `python build.py --out D/成品`。评审须读真实交付、同机位对比及摘要，说明问题坐标；`review --rework` 后按需用 send_message 只退给相关角色，重新生成受影响证据，超限如实报告。不要上传团队目录。

## 2. 分阶段 CLI（输出保持简短）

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
