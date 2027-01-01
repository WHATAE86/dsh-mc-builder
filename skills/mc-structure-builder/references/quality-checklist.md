# 严格验收清单与交付审查闸门

## 审查总则（硬性）

1. **针对最终文件。** 每项检查都必须作用在最终写出的 `.litematic` 对应模型上；审计报告的 `sha256` 必须等于最终文件哈希。
2. **逐项给证据。** 每项都要有检查编号、通过状态与量化 detail（列数、格数、缺口数、可达数等）；禁止只写“看起来没问题”。
3. **全量不抽样。** 支承项要检查全部列/全部目标格；可达项要 BFS 全部目标；水体要检查全部水格。
4. **改了就重跑。** 任何生成代码/参数/装饰的改动，都按“格式校验 → 审计 → 预览 → 审查闸门”全链重跑；不得只重跑某一项。
5. **失败不交付。** 任何 FAIL 或未覆盖的必要项都必须修复重跑；不得跳过、不得“基本通过”。用户反馈暴露的缺陷类型要补进项目审计。
6. **闸门兜底。** 只有 `review_gate.py` 输出 PASS（`交付审查报告.json` 中 `ok=true`、退出码 0）才允许交付。

## 检查项与编号

### A. 格式与一致性（`validate_litematic.py` / `validate_litematic`）

| 编号 | 检查 | 通过标准 |
|---|---|---|
| A1 | gzip + NBT 可解析 | 字节流完整消耗，根字段齐全（`validate_litematic` 的 ok=true） |
| A2 | 版本 | `Version=7`、`SubVersion=1`、`MinecraftDataVersion` = 目标版本（26.3 → 5023） |
| A3 | 尺寸 | `EnclosingSize` 与 `--size X,Y,Z` 精确相等；区域 `Size` 一致；Position 为 0 |
| A4 | 调色板 | 条目仅 `Name`/`Properties`；状态唯一；只含目标版本存在的方块；索引 0 为 air |
| A5 | 位流 | `Len(BlockStates) = ceil(N*bits/64)`；`bits = max(2,(P-1).bit_length())`；无越界索引 |
| A6 | 计数 | 解码后非空气数 = `Metadata.TotalBlocks` = 生成器统计 |

### B. 支承类（`foundation_audit` / `support_audit`）

| 编号 | 检查 | 通过标准 |
|---|---|---|
| B1 | 基础落地 | **必须项**。每个主要建筑体量（含台基/桥墩/塔基）每一列：(x,z) 最低格正下方紧邻为实体（y=0 视为落地）。**悬空列数 = 0**。按体量分别报告，例如基础、上层主体各查一次。 |
| B2 | 台基/地基连续 | 台基顶面以下到地形/基座为连续实心；上层承托全部列数。 |
| B3 | 屋顶/主要水平体量支承 | **必须项**。屋顶基座（含最外檐）、挑台、桥面、阳台、雨棚等每一格正下方为实体或由明确的柱/斜撑承托（承托件本身也要逐根查落地）。**支承缺口 = 0**；挑檐先补底板或斗拱/斜撑再查。 |
| B4 | 附属构件 | 塔尖、宝刹、斗拱、栏杆柱、装饰件、树木：从下往上连续，底部有实体支承；悬索/吊杆连成一体。 |
| B5 | 悬空/游离装饰与连通性 | **必须项**。`audit.attachment_audit(g)`：按 6 邻域连通分量检查所有非空气方块，每个分量必须接到底层（y=0，经地形/地基接地）或是已声明的浮空结构。小连通块（<32 块）未接地 → `floating_component`（如悬浮在桌面上方的方块/地毯/蜡烛）；大连通块未接地 → `floating_structure_undeclared`，用户同意的浮空岛用 `allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...]` 或 `allow_ungrounded_large=True` 显式声明并说明。阈值：`problems == 0`。 |

B1 判定：体量 mask 某列最低非空气格为 y0；若 y0=0 或 `solid[y0-1, x, z]` 为真则通过，否则记 unsupported，并记录向下到下一个实体的空隙深度。用户明确同意的悬浮设计需在 detail 写明豁免范围。

### C. 连通类（`flood_from_seeds` + 自写检查）

| 编号 | 检查 | 通过标准 |
|---|---|---|
| C1 | 门洞贯通 | 有门/入口时**必须项**。每处入口逐行逐列验证：从室外经门洞到室内连续可通行（门洞宽度内无残留墙/内衬/门槛方块堵路；可跨 1 格门槛）。 |
| C2 | 楼梯净空与连续 | 有楼梯/多层时**必须项**。每段楼梯每个踏步上方至少 2 格净空；楼梯段落连续、平台衔接不冲突；换层楼梯不占上层走廊。 |
| C3 | 室内可达 | 有室内时**必须项**。可通行格（默认空气）6 邻域 BFS：从入口外侧/入口出发，每个带楼板的室内层都能到达；堵点必须打通或改布局。目标数=可达数。 |
| C4 | 无越界 | 所有非空气格在 `[0,X)×[0,Y)×[0,Z)` 内（`Grid` 写入即越界报错；报告中记录 bbox）。 |
| C5 | 朝向与配对一致性 | **必须项**。`audit.orientation_audit(g)`：`problems == 0`。检查每块楼梯的状态完整且 `facing` 与几何一致（bottom：facing 同层或上一层有实体/楼梯/平台；top：镜像判据）；门 lower/upper 在 y/y+1 成对且 facing/hinge/open/powered/waterlogged 一致；床 foot/head 沿 facing 相邻同朝向；两格高花 lower/upper 上下成对。阈值：`problems = 0`；故意装饰朝向用 `allow=[...]` 列明并在 detail 说明。 |
| C6 | 玩家尺度可达性 | **必须项**。`audit.walkability_audit(g, seeds=[室外主入口脚部坐标...], targets=[各层/各主要房间脚部坐标...])`：按 Minecraft 玩家 1×1.8 建模（支撑上方需 2 格可通行；0.5 台阶可直接上，可跳 1 格、下 3 格；门视为可开启；栅栏/墙/玻璃板/熔岩阻挡）。阈值：`unreached == 0` 且 `seeds_used > 0`。种子与目标要覆盖：主入口→门厅→各层楼梯顶→二层/上层主要房间（有多层时必须验证能经楼梯上楼）。可加 `region=` 限定主通行区域以控耗时。 |
| C7 | 楼梯真实性 | **必须项**。`audit.stair_audit(g)`：检查每块楼梯下方有支撑（梯梁/楼板，`stair_unsupported`）、上方 2 格净空（`stair_headroom`）、顶层同层平台（`stair_no_landing`）、底层可站立地面（`stair_no_approach`）、净宽（1 格 `stair_too_narrow` 为问题，2 格为警告；主楼梯建议 ≥3）；并检测顶盖下的**实心阶梯状楔形假楼梯**（`solid_wedge_stair`）。阈值：`problems == 0`；仅非通行装饰台地/看台/屋顶造型可用 `allow_solid_wedges=[(x0,x1,y0,y1,z0,z1), ...]` 显式登记并在 detail 说明理由。 |
| C8 | 入口比例、对齐、连续性、显眼度与门的选择 | **必须项**。`audit.entrance_audit(g)`：大拱门/大开口/大拱窗（含玻璃填充）下只塞小门（`small_door_in_large_opening`：开口宽 ≥ 门宽+2，或门比开口窄却明显更矮）；门中心与所在拱门/大开口/拱窗中心偏移 >0.75 格（`door_misaligned_with_opening`）；同一门洞并排 ≥5 扇单格门像栅栏/柜门（`door_row_overuse`，门是可选的，宽大拱门/门廊优先敞开/铁栅闸门/自定义大门）；宽走廊配窄入口（`narrow_entrance`）；暗角入口无任何灯/旗帜/招牌标识（`hidden_entrance_unmarked`）；入口被堵（`entrance_blocked`）；门悬空（`door_floating`）。阈值：`problems == 0`；纯装饰门用 `allow=[(x,y,z)...]` 跳过。**不要求必须有门**；宽门占满开口宽度时允许上方留高气窗/拱心装饰。 |

### D. 流体类（`fluid_containment_audit` / `water_containment_audit`）

| 编号 | 检查 | 通过标准 |
|---|---|---|
| D1 | 流体围护 | 有水/熔岩等流体时**必须项**。每个 `minecraft:water`、`minecraft:lava` 格：水平四邻与正下方均为实体方块或同类流体（网格边界视为开放 → 计为泄漏）。**泄漏数 = 0**。用 `audit.fluid_containment_audit(g)` 或 `water_containment_audit(g)`。 |
| D2 | 只放静止源 | 调色板中水/熔岩只含 `water[level=0]` / `lava[level=0]`，无流动 level 状态（气泡柱按需，并说明位置）。 |
| D3 | 室内流体景观 | 与 D1 同标准，且不淹没通道/楼梯口（与 C2/C3 联动重查）；流体不得被当作承重面（B1/B3 已按非实体处理）。 |

### E. 内容与预览

| 编号 | 检查 | 通过标准 |
|---|---|---|
| E1 | 体量清单落地 | 设计确认单里列出的每个体量都在数据中非空且位置正确。 |
| E2 | 室内陈设 | 要求的每个室内层有楼板与功能陈设（床/桌/椅/灯/画/织物等位置合理）。 |
| E3 | 预览自查 | 生成并亲自查看 `预览/正面立面.png`、`右侧立面.png`、`俯视平面.png`、关键剖面，以及至少 3 张 `render.render_perspective` 玩家视角近似透视图（入口/楼梯/大厅或走廊）；无悬空/断层/明显比例失衡/机械窗格/假楼梯/小门大拱/暗角入口；预览文件存在。 |
| E4 | 交付声明 | 原创/复刻标注正确；未游戏内实测须声明；旧版不再推荐加载须注明。 |
| E5 | 精美度打磨、去方盒化、艺术与场地融合 | **必须项**。按 `design-guide.md` 第 9、13、14 节逐项自查并记录：至少完成一轮“看预览→找粗糙处→改进→重跑全链”的打磨；detail 写明打磨前后改了什么（轮廓层次/体量主次/立面进深/材质配色/装饰母题/灯光/室内/园林），**必须列出去方盒化措施**（平面变化/屋顶形式 ≥2 种/立面线脚/曲线造型用的 `curves` 函数与体量/每个主要建筑 ≥2–3 个非方盒特征），**明确确认无整面等距复制同款方窗、无大面积高对比棋盘格铺地、无克隆建筑**；并写明**艺术发挥与场地融合**（地标焦点/非对称或分区叙事/色彩节奏；环形或坡地建筑如何顺应弧线与地形用 `annulus_offsets`/`arc_offsets`/台地/挡土墙/台阶/坡道/露台/花坛/绿化衔接；明确确认没有孤立方盒平台直接摆在草地/草坪上、无悬空装饰 B5 问题），列出实际使用的形状方块、流体、灯具、植被等语汇统计。 |
| E6 | 原创声明与参考来源 | **必须项**。detail 写明：原创设计声明；若做过网络调研，列出参考来源（标题/链接）并说明只提炼语汇未照搬；若未调研写“未做网络调研，基于内置风格目录原创”；若用户提供底稿照做，注明底稿来源。 |
| E7 | 场地饱满度（不改用户设想） | **必须项**。`audit.coverage_audit(g, ground_y=...)` 并写入 detail：`ground_coverage`（参考目标 ≥ 0.90）、`above_ground_coverage`（参考目标 ≥ 0.65，推荐 ≥ 0.75）、`blank_ground_columns`（应尽量少），并写明用户原始设想的结构硬约束（如圆环）及是否得到保持。**覆盖率目标只能在用户设想的结构之内追求**：不达标先在不改结构的前提下补建配楼/塔楼/连廊/院墙/庭院/园林/广场小品等真实体量后重跑；若结构本身受限（如仅环形/大面积留白），以用户设想为准并在 detail 写“受用户结构设想约束，覆盖率 X%”，不得为凑数字修改结构；水域/广场等有意留空须说明用途并有池岸、灯柱、花坛、码头、雕塑等细节。示例演示项目可在 detail 中说明为固定演示尺寸。 |
| E8 | 审美评分表（10 维，客观交叉核对） | **必须项**。`audit.aesthetic_rubric(g, scores, evidence, building_report=geo)`：对 `silhouette / massing / facade_depth / roof_artistry / material_color / window_rhythm / interior_richness / site_integration / circulation_clarity / originality_detail` 十个维度各打 1–5 分并写**具体证据**（方块/函数/位置/数量/改进前后）。阈值：十维齐全、每项有证据、**单项 ≥3、均分 ≥4.0**；**必须传入 E9 的 `building_report`**，要求 `objective_ok`（main_buildings ≥1、boxy_buildings=0、flat_facade_buildings=0、repetitive_pairs=0）且自评不得与客观指标矛盾（boxy>0 却给 massing/silhouette≥4、flat>0 却给 facade_depth≥4、repetitive>0 却给 originality_detail≥4 均判不一致）；闸门 G7 独立核对分数、证据与 objective。执行两轮迭代：第一轮修 C6/C7/C8 与 E9，第二轮挑 E8 最低 2 项改造并重跑，E5 写明两轮改进。 |
| E9 | 体量造型、核心体量与重复度（确定性去方盒化） | **必须项**。`audit.building_audit(g, buildings)`：登记每栋主建筑 `{名称: (x0,x1,y0,y1,z0,z1)}`（bbox 紧贴建筑自身，y0 取建筑自己的地基/地板层，不含周围地形/广场；必要时 `footprint_y=(lo,hi)`）；footprint 取 bbox 内非空气柱**最大 4-连通分量**并填洞（排除周边树/装饰干扰）。逐栋检查：`boxy_footprint`（(rect_ratio≥0.90 且 corners≥3) 或 rect_ratio≥0.97）；`boxy_core`（形态学开运算 r=min(12,max(3,round(0.18×外接矩形短边))) 剥离角塔/凸窗/小门廊后，核心仍为纯矩形：(core_rect_ratio≥0.95 且 core_corners≥3) 或 core_rect_ratio≥0.985）；`flat_facade`（facade_depth<2：20%–80% 高度带内四面墙中段 60% 外缘坐标变化范围 <2）；`flat_wall`（每面墙在该高度带内最长连续同一外缘坐标 ≥40 格（`flat_wall_run`）——超长平直大墙面即方盒感，正常 L/U 翼墙 18–26 格不受影响；必须用壁柱/扶壁/凸窗/门廊/阳台/窗框等 2–3 格进深每隔 4–6 格打破）；`repetitive_building_shape`（两栋主建筑归一化 footprint IoU≥0.90 克隆模板）。阈值：`problems==0`、`main_buildings≥1`、`boxy_buildings=0`、`flat_facade_buildings=0`（含 flat_wall）、`repetitive_pairs=0`。 |
| E10 | 建筑密度与数量（允许范围内尽量做建筑） | **必须项**。`audit.building_density_audit(g, buildings, allowed_mask=None)`：可建陆地默认取有非空气方块的列（浮岛/山地按实际占用列，不依赖单一 ground_y），可用 `allowed_mask` (X,Z) 限定用户设想的可建范围。建筑 footprint 并集 / 可建陆地面积 `built_ratio` 目标 **≥0.30（推荐 ≥0.40）**；主建筑数量 `building_count ≥ min_buildings`（陆地 <4000 格时最少 1 栋，否则 `max(3, round(land_area/12000))`）。不达标报 `buildings_too_sparse` / `too_few_buildings`：在用户设想允许范围内继续增加真实建筑体量（配楼/殿堂/学院/工坊/仓房/民居/塔楼/门亭/天文台/商店/码头仓等，且每栋形态不同并通过 E9），不要只用草坪/广场/树木占满土地。 |

## 交付审查闸门（`scripts/review_gate.py`）

```bash
python "<基目录>/scripts/review_gate.py" "<结构文件.litematic>" \
  --data-version 5023 --size X,Y,Z \
  --audit 审计报告.json --preview 预览 --out 交付审查报告.json
# 无室内时加 --no-interior；有其他必备项用 --require C1,C2
```

闸门自动检查：

- 结构文件格式校验通过（`validate_litematic`），DataVersion 与 `--size` 匹配；
- `审计报告.json` 存在、`ok=true`、所有检查 `ok=true`，其 `sha256` 等于**最终文件** SHA-256；
- 必备检查编号均已 PASS：`A1`、`B1`、`B3`、`B5`、`C5`、`C6`、`C7`、`C8`、`E5`、`E6`、`E7`、`E8`、`E9`、`E10`；有水/熔岩自动加 `D1`；无 `--no-interior` 时加 `C3`（可用 `--require` 追加，如 `C1,C2`）；
- G7 审美评分表：E8 的 `data` 必须含全部 10 维 `scores`（1–5 整数）与 `evidence`（非空），单项 ≥3、均分 ≥4.0，且含 `objective`（E9 客观指标摘要：main_buildings≥1、boxy/flat/repetitive=0、objective_ok=true、inconsistencies 为空）；
- G8 体量造型审计：E9 的 `data` 必须存在且 `ok=true`、`problems=0`、`main_buildings≥1`、`boxy_buildings=0`、`flat_facade_buildings=0`、`repetitive_pairs=0`、`buildings` 非空；
- G9 建筑密度审计：E10 的 `data` 必须存在且 `ok=true`、`problems=0`、`land_area>0`、`built_area>0`、`built_ratio≥target_built_ratio`（≥0.30）、`building_count≥min_buildings`；
- `--preview` 目录存在且至少含 2 个 PNG（应包含正面立面与剖面/俯视）。

闸门失败时逐条看 `交付审查报告.json` 的 `failures`，修复后重跑整条链，直到 PASS。

## 审计报告格式（`mcgen.audit.AuditReport` 生成）

```json
{
  "title": "雪山城堡 结构审计",
  "file": "C:/.../雪山城堡_200x120x300.litematic",
  "sha256": "<最终文件 sha256>",
  "checks": [
    {"id": "A1", "name": "格式校验", "ok": true, "detail": "..."},
    {"id": "B1", "name": "基础落地", "ok": true, "detail": "主楼 1200 列，悬空 0"},
    {"id": "B3", "name": "屋顶支承", "ok": true, "detail": "屋顶 860 格，缺口 0"},
    {"id": "C3", "name": "室内可达", "ok": true, "detail": "320/320 可达"},
    {"id": "D1", "name": "水体围护", "ok": true, "detail": "96 水格，泄漏 0"},
    {"id": "E3", "name": "预览自查", "ok": true, "detail": "已查看 4 张预览"},
    {"id": "C5", "name": "朝向与配对一致性", "ok": true, "detail": "楼梯 120 块 facing 全部与几何一致；门 8/8 成对；床 6/6；高花 10/10；problems=0"},
    {"id": "E5", "name": "精美度打磨", "ok": true, "detail": "第一轮打磨：补檐口线脚/窗框/灯串/花箱……"},
    {"id": "E6", "name": "原创声明与参考来源", "ok": true, "detail": "原创设计；网络调研参考：<标题/链接>（只提炼语汇）"},
    {"id": "E7", "name": "场地饱满度", "ok": true, "detail": "ground_coverage=0.94, above_ground_coverage=0.72, blank_ground_columns=3（水池区域，有驳岸与灯柱）"},
    {"id": "C6", "name": "玩家尺度可达性", "ok": true, "detail": "从入口到二层 4/4 目标点可达", "data": {"unreached": 0}},
    {"id": "C7", "name": "楼梯真实性", "ok": true, "detail": "18 块楼梯，宽 3，净空/平台/梯梁全过，problems=0，实心假楼梯=0", "data": {"problems": 0}},
    {"id": "C8", "name": "入口比例、连续性与显眼度", "ok": true, "detail": "2 扇门 1 组入口，门洞 2x2 开口 2x3，problems=0", "data": {"problems": 0}},
    {"id": "E8", "name": "审美评分表", "ok": true, "detail": "均分 4.1 最低 4", "data": {"scores": {"silhouette": 4}, "evidence": {"silhouette": "..."}, "average": 4.1}}
  ],
  "passed": 14, "total": 14, "ok": true
}
```

把审计写成项目里的 `audit.py`（参考 `scripts/example_house.py` 的 `run_audits`），报告保存为 `审计报告.json`。

## 常见缺陷与修法（来自真实迭代，详见 case-potala.md）

1. **主体整体悬空**：上层坐落在低地形上 → 回填基础/台基到最低点；按体量跑 B1。真实案例：红宫 17,000 列里 16,576 列下方是空气、平均空隙 44.89 格，旧审计 47/47 却全绿。
2. **屋顶出檐悬挑**：檐下无承托 → 补连续木构底板，或斗拱/斜撑并逐根落脚；跑 B3。真实案例：主金顶 8,245 格基座中 2,755 格下方是空气。
3. **门洞被内衬堵住**：只挖穿外墙厚度 → 门洞连内衬一起贯通，C1 逐行逐列复查。
4. **楼梯头顶被占**：窄单井回转梯下一步占了上一段头格 → 改宽双列 U 型回转梯，逐踏查 C2。
5. **水源外漏**：只放水没砌池壁/池底 → 补池沿与池底，D1 复核（真实案例修到 6,574 格水源 0 泄漏）。
6. **装饰改变通行/围护**：加家具、水景、屏风后必须重跑 C3/D1。
7. **形状方块/流体用错**：写了目标版本不存在的方块 ID 或属性（如把 `oak_stairs` 当属性、`water` 用流动 level）→ 按 `block-palette.md` 写全正确状态，换版本时先核对；离线校验不能判断 ID 是否存在，须如实声明未游戏内实测。
8. **精美度不足**：只求“能通过审计”，轮廓单调、立面一平面、无装饰/灯光/园林 → 按 E5 做至少一轮打磨：加檐口线脚、窗框壁柱、腰线、收分、退台、灯串、花箱、内饰陈设与园林小景，然后全链重跑。
9. **照搬参考**：把网上某个作品/投影逐块复制 → 只提炼风格语汇做原创融合，E6 列出参考来源并声明原创。
10. **楼梯方向错/有的对有的错**：手写 facing 或把一跑的 facing 照抄给镜像/U 形另一跑 → 用 `shapes.stairs` / `shapes.stair_flight` 按各自上坡方向生成；bottom 楼梯 facing = 上坡方向；跑 `orientation_audit` C5 到 problems=0。
11. **门/床/高花/柱子等配对或方向错误**：只放半截、上下 hinge/facing 不一致、床脚头反向、竖直柱子 axis 写成 x → 用 `shapes.door/trapdoor/bed/tall_plant/pillar/axis_fill`，跑 C5 复核。
12. **建筑空旷、大片空地未利用**：主体孤零零、周围大片空草地/虚空 → 按 design-guide 第 11 节**在用户设想的结构之内**补建配楼/塔楼/连廊/院墙/庭院/广场/园林/小品，用 `coverage_audit` 写 E7，尽量达到地面层 ≥90%、地上列 ≥65%（推荐 ≥75%）；**不得为了覆盖率改结构**，结构受限时以用户设想为准并在 detail 说明。反过来，**为了凑覆盖率/饱满度擅自改变用户要求的结构（如把圆环改成方形、删改环带、移动轴线）是严重违规**，必须还原用户设想。
13. **方块语汇单调**：只用石材/木材/混凝土方盒 → 加入楼梯线脚、台阶腰线、栅栏/玻璃板、灯具、植被、铁砧/避雷针/末地烛/钟/酿造台/炼药锅/砂轮/切石机/锻造台/蜂箱/讲台等装饰功能方块（按目标版本写全状态）。
14. **建筑有棱有角、方盒感重**：清一色长方体+直线三角顶、平墙+等距方窗、整片高对比棋盘格广场、同款房子整排复制 → 按 design-guide 第 13 节去方盒化：翼楼/L/U 平面、圆塔（`curves.cylinder`）、圆锥/穹顶/洋葱顶（`curves.cone_roof/dome/layered_dome`）、拱窗（`curves.arch_offsets`）、弧线坡顶、老虎窗、门廊、凸窗、半木构架、壁柱腰线檐口、阳台栏杆；广场用低对比混色/环形/放射/镶边铺装；相邻建筑改变面宽/层数/屋顶/配色/退界。E5 detail 记录。
15. **网络调研失败卡死或编造来源**：搜索超时/0 结果反复调用同一引擎、Wikipedia 被抓取器 SSRF 拦截仍反复请求、把没取到的内容编成参考来源 → 按 SKILL 第 2 节“调研失败与降级”：换短关键词和可访问域名（minecraft.wiki/zh.minecraft.wiki 等）最多 1–2 次；失败就停，改用内置风格目录与通用知识，E6/交付如实写“调研受限/未做网络调研”；只列实际取回或有摘要的来源。
16. **曲线/拱窗造型后审计异常**：圆塔/穹顶加了却没进 B1/B3 审计范围、洋葱顶向上变宽悬空、弧形楼梯 facing 错 → 把新增曲线体量纳入对应审计 mask；`layered_dome` 向上变宽用 `check_monotonic=False` 并补支承/专项审计；圆环屋檐楼梯用 `shapes.stairs_toward_point` 并跑 C5。
17. **方盒平台直接摆在草坪/环形草地上、与地形不协调**：草地上一块白色方台基+方盒屋顶，与环带弧线无关 → 按 design-guide 第 14 节让建筑顺应场地：用 `curves.annulus_offsets`/`arc_offsets`/`disc_offsets` 做弧形/扇形/环形平面与回廊台地，沿切线/放射方向布置；高差用梯田台地、挡土墙、台阶、坡道、拱桥、露台衔接；底部用勒脚/基座/铺装/花坛/绿化融入地形；大胆设计地标焦点、分区叙事与非对称构图。E5 必须写明艺术与场地融合做法。
18. **大型结构单文件过大/不好摆放却没分区，或分区后丢了完整版**：任一轴 > 512 格、非空气 > 约 150 万、用户要求分块或加载卡顿 → 主文件过闸门后运行 `scripts/split_litematic.py`（`--out out/分区 --tile-size 256 --name <建筑名>`），交付时**必须同时保留并交付**：完整未分区主文件（原样留在 `out/`，未被删除/移动/改写，sha256 不变）+ `分区/` 内各独立 `.litematic`（文件名自带分区序号/网格坐标/坐标范围）+ `分区清单.json`（含 `full_file`）+ `分区说明.md`，并在正文先列完整版文件名、再列每块编号/范围/放置 offset 与拼法。只交分区不交完整版、或用分区覆盖完整版都算不合格，必须补回完整版。
19. **实心阶梯墙/假楼梯（图三式违和）**：用完整方块逐列加高堆成楼梯剪影，玩家走不上去，或者楼梯被楼板/天花板压住进不去 → C7 `solid_wedge_stair` / `stair_headroom`；删除实心楔形，改用 `shapes.staircase`（真楼梯方块、≥3 宽、阶梯状梯梁、净空、顶层平台），上层楼板在楼梯投影处开楼梯井；仅室外装饰台地可用 `allow_solid_wedges` 显式登记。C6 必须验证能走到上层。
20. **大拱门底下塞两扇小门**：门洞 2×2 却嵌在 5×6 大拱门里（图二式比例失调）→ C8 `small_door_in_large_opening`；用 `shapes.double_door(count=开口宽度)` 做同宽大门，或留空做敞开拱门/门廊，或拱上部填窗棂/拱心石/彩绘玻璃。
21. **宽走廊配窄入口 / 入口藏在无标识暗角**：走廊 4 宽却 1 宽门（C8 `narrow_entrance`）；入口在凹角且无灯/旗帜/招牌（C8 `hidden_entrance_unmarked`）→ 入口加宽到 ≥走廊宽-1（公共入口 ≥3 或做大门）；角落入口可保留，但加灯/旗帜/招牌/门廊台阶；主入口尽量居中显眼。
22. **火柴盒房子、审美差、不同 AI 水平不一**：只用 E5 一句“精美”没有量化 → 按 `architecture-rationality.md` 填 E8 10 维评分表（每项证据），用 `render_perspective` 生成入口/楼梯/大厅透视并亲自看图；执行两轮迭代（先 C6/C7/C8，再挑 E8 最低 2 项改造），直到单项 ≥3、均分 ≥4.0。
23. **装饰/家具悬浮（B5）**：桌面上方漂浮的方块、地毯、蜡烛，或与主体不相连的零散构件 → `audit.attachment_audit(g)` 会报 `floating_component`；摆件放到桌面/地面/台面上，吊灯用灯笼或 `chain` 连到天花板，壁挂物贴墙；浮空岛等用户同意的悬浮结构用 `allow_floating_boxes` 显式登记。
24. **小门在大拱窗/玻璃拱门下、门与拱不居中（C8）**：大拱门（含玻璃/彩窗填充的拱形大窗）下塞 2 格小门且偏向一边 → `entrance_audit` 报 `small_door_in_large_opening` / `door_misaligned_with_opening`；用 `shapes.grand_entrance(g, center=..., width=..., height=..., gate="doors"|"bars"|"open", frame_base=...)` 一步生成居中、比例协调的大门，或做敞开拱门/门廊，或在上部加窗棂/拱心石/雕饰；宽门占满开口宽度时上方可留高气窗。
25. **反复出现长方形方盒房子/加角塔仍方正/同模板克隆（E9）**：白墙长方体+条纹坡顶换色复制、或长方体+四角圆塔/凸窗 → `building_audit(g, buildings)` 报 `boxy_footprint` / `boxy_core` / `flat_facade` / `repetitive_building_shape`；改用 L/U/T/十字/八角/切角/圆弧平面（`curves.l_shape_offsets/u_shape_offsets/t_shape_offsets/cross_offsets/octagon_offsets` + `shapes.footprint_walls/footprint_floor`），加凸窗（`shapes.bay_window`）、角塔（`curves.cylinder+cone_roof`）、门廊/半圆后殿/翼楼、双坡/四坡/穹顶等不同屋顶（`shapes.gable_roof/hip_roof`），立面做 ≥2 格凹凸（`shapes.stepped_terrace` 等）；每栋主建筑不同形态，不再克隆。
26. **一个门洞并排 5 扇以上小门像栅栏（C8）**：`door_row_overuse` → 门是可选的；宽大拱门/门廊改敞开（`grand_entrance(..., gate="open")`，也是宽门默认）或铁栅/闸门（`gate="bars"`）或自定义宽大双开大门；不要机械排一排单格门。
27. **建筑太少、空地只做草坪/广场/树（E10）**：`building_density_audit` 报 `buildings_too_sparse` / `too_few_buildings` → 在用户设想允许范围内增加真实建筑体量（配楼、殿堂、学院、工坊、仓房、民居、塔楼、门楼、亭阁、天文台、图书馆、商店、码头仓等），提高建筑 footprint 占地率到 ≥30%（推荐 ≥40%），主建筑数量达到 `min_buildings`；`allowed_mask` 可把可建范围限定在用户允许的区域（如圆环带），不得修改用户设想结构。
28. **加角塔/凸窗后仍显方正、大片平墙（E9 v3）**：`boxy_core`（核心仍为纯矩形）或 `flat_wall`（单侧连续 ≥40 格墙面同一外缘坐标）→ 主体核心改用 L/U/T/十字/八角/切角/圆弧平面或真实翼楼/半圆后殿（`curves` + `shapes.footprint_walls/gable_roof/hip_roof`）；沿每面墙每隔 4–6 格做 2–3 格进深的壁柱/扶壁/凸窗/门廊/阳台/窗框/退台，打破大平墙。
