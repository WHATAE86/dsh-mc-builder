# 建筑合理性与审美提升指南（跨模型通用）

不同 AI 的审美与空间感差异很大，但**“能不能走、比例对不对、像不像真的建筑”是可以量化检查的**。本页把常见翻车（实心假楼梯、小门塞大拱门、宽走廊窄入口、角落藏入口、火柴盒房子）变成硬规则、助手函数与确定性审计 C6/C7/C8/E8。无论你是哪个模型，**按规则做 + 跑审计 + 看透视预览** 就能稳定提高。

> 前提不变：**用户设想第一**（圆环就是圆环）、**每次必问版本**、朝向用 `mcgen.shapes`、去方盒化与场地融合见 `design-guide.md` 第 13/14 节。

## 1. 楼梯：必须是真楼梯，不能是“实心阶梯墙”

### 1.1 反例与正例

- **反例（C7 会报 `solid_wedge_stair`）**：用完整方块逐列加高堆出一个三角形/阶梯状实心墙（`for i: g.fill(x0+i, x0+i, y0, y0+i, z0, z1, "stone_bricks")`），看起来像楼梯剪影，但玩家根本走不上去，还挡光挡路——这是“方盒感 + 不合理”的头号问题。
- **正例（C6/C7 全过）**：用 `shapes.staircase` 生成真正的 bottom-half 楼梯方块，带梯梁、净空、顶层平台，像下面这样：

```python
from mcgen import Grid, shapes, audit
g = Grid(80, 60, 80)
# 地面/楼板：y=4 满铺，顶面高度 5.0
g.fill(0, 79, 0, 4, 0, 79, "stone_bricks")
# 二层楼板 y=10（顶面 11.0），在楼梯上方留出楼梯井洞口
g.fill(8, 40, 10, 10, 10, 40, "oak_planks")
g.clear(11, 16, 10, 10, 13, 15)          # 楼梯井
# 真楼梯：6 级、3 格宽、向东上、每级下方一块梯梁、顶部 1 格平台（接二层）
shapes.staircase(g, 11, 5, 13, "east", steps=6, width=3, base="oak",
                 support="stone_bricks", landing_depth=1, landing_base="oak_planks",
                 clear_headroom=True)
```

### 1.2 硬性规则（C6/C7 检查）

| 项目 | 要求 | 审计 |
|---|---|---|
| 楼梯方块 | 通行楼梯必须用 `*_stairs` 真楼梯（bottom half）；禁止用实心方块堆阶梯楔形冒充 | C7 `solid_wedge_stair` |
| 宽度 | 主楼梯/公共楼梯 **≥3 格**；塔内/服务梯 ≥2 格；**禁止 1 格宽** | C7 `stair_too_narrow` / 2 格警告 |
| 净空 | 每级上方至少 **2 格可通行净空**（玩家 1.8 高）；楼梯井必须开洞，不能被楼板/天花板/装饰堵住 | C7 `stair_headroom` |
| 支撑 | 每级楼梯下方有实体支撑（梯梁/墙），不悬空；推荐 `support=` 生成阶梯状梯梁（不要填成实心三角墙） | C7 `stair_unsupported` |
| 起点/终点 | 底层踏步后方有可站立地面/通道；顶层踏步前方同层有平台（落脚面） | C7 `stair_no_approach` / `stair_no_landing` |
| 可走通 | 从室外主入口能经门、楼梯走到各层目标点（步高 ≤0.5 正常上台阶，可跳 1 格，可下 3 格，门视为可开启） | C6 `walkability_audit` |
| 栏杆 | 开放侧推荐栏杆/扶手（栅栏/石墙/玻璃板/铁栏杆），高处临空必须有；不要用实心墙把楼梯围死 | E5/E8 |
| 分段 | 每 8–10 级设休息平台/转向；U 形双跑每跑分别调用 `shapes.staircase`，各自传上坡方向 | C5/C7 |

**什么时候允许实心阶梯？** 仅限**非通行装饰**：室外纪念大台阶/台地、看台/阶梯剧场、屋顶/檐口造型、花园梯田。它们必须不承担楼层通行，且在 C7 里用 `allow_solid_wedges=[(x0,x1,y0,y1,z0,z1), ...]` 显式登记并在 detail 说明理由；**室内楼梯、楼层之间、任何玩家需要走上去的地方一律禁止**。

### 1.3 悬空装饰与摆件：必须落在支撑上或与主体相连（B5）

- **反例（B5 报 `floating_component`）**：室内桌子上方凭空飘着一块陶瓦/红色方块、蓝色地毯浮在半空、蜡烛悬在空中——与地面及主体完全不相连，明显不合理。
- **规则**：任何非空气方块都必须与地面（y=0 的地形/地基）连通，或者用链条/墙挂/支架/桌面/书架等与主体连接：
  - 桌面摆件放在桌面上（与桌面接触）；吊灯用灯笼直接挂在天花板下或通过 `chain` 与天花板相连；壁灯/火把/旗帜/告示牌贴在墙上；地毯铺在楼板上；花盆放在地面/台面。
  - 不要用“凭空漂浮的方块+地毯+蜡烛”凑装饰；想表现魔法/悬浮效果，必须有可见的支撑/连接件（柱、链条、底座、书架、花架）或明确向用户说明并登记豁免。
- **审计**：`attach = audit.attachment_audit(g)`，`problems` 必须为 0。它用 6 邻域连通分量检查：小连通块（<32 块）未接地 → `floating_component`；大连通块未接地 → `floating_structure_undeclared`，浮空岛/浮空平台等用户同意的悬浮结构需显式 `allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...]` 或 `allow_ungrounded_large=True` 并在 detail 说明用户已同意悬浮。
- 注意：吊灯只有与上方方块/链条相邻时才连通；如果灯笼与天花板之间隔了空气，同样会被判为悬空。

## 2. 门与入口：比例协调、显眼、连续

### 2.1 反例与正例

- **反例（C8 报 `small_door_in_large_opening`）**：做了一个 5 格宽 6 格高的大拱门，却在底部正中塞两扇 1 格宽的小门（门洞 2×2）——比例失调、像玩具。大拱门应配同宽大门，或直接做成敞开的拱门通道，或拱上部用窗棂/拱心石/雕饰/彩窗填充。
- **正例**：拱门宽度 = 门宽，门高与拱高协调：

```python
# 2 格宽、3 格高的拱门洞 + 2 格宽双开门（上面 1 格为气窗，比例协调）
shapes.archway(g, 15, 5, 9, width=2, height=3, axis="x", depth=1, style="round", fill=None)
shapes.double_door(g, 15, 5, 9, "spruce", facing="south", axis="x", count=2)

# 宽 5 的大拱门/门廊：门是可选的！这种敞开式大门通常不放门更好看（或做铁栅/闸门）
shapes.archway(g, 30, 5, 9, width=5, height=6, axis="x", depth=2, style="pointed", fill=None)
# 或者用 grand_entrance，宽门默认 gate="auto" → 敞开拱门（不放门）
shapes.grand_entrance(g, center=15.0, y0=5, wall_coord=9, width=5, height=7,
                      axis="x", facing="south", style="pointed", frame_base="stone_bricks")

# 想放门就明确选择：gate="doors"（同宽多扇门，建议宽 2-4）/ "bars"（铁栅/闸门）/ "open"（敞开拱门）
shapes.grand_entrance(g, center=16.0, y0=5, wall_coord=9, width=2, height=3,
                      axis="x", facing="south", style="round", gate="doors", door_base="spruce")
```

> **门是可选的（怎么好看怎么来）**：入口不一定非要放门——大型拱门/门廊可以做敞开通道，或放铁栅/闸门、双开大门、宽大自定义门；由你根据建筑用途（神殿/市政厅/学院/民居）与风格自行判断。**不要在同一个门洞并排排 5 扇以上单格门**（看起来像栅栏/柜门，C8 会报 `door_row_overuse`）；C8 只惩罚“比例失调/偏位/过窄/无标识暗角/排门过多”，不要求必须有门。

### 2.2 硬性规则（C8 检查）

| 项目 | 要求 | 审计 |
|---|---|---|
| 比例 | 门宽/门高不能远小于所在拱门/开口/大拱窗（含玻璃填充的拱窗）：开口宽 ≥ 门宽+2，或门比开口窄却明显更矮 → 返工；宽开口优先做敞开拱门/门廊（`gate="open"`）或铁栅/闸门（`gate="bars"`），窄门才放双开门；宽门占满开口宽度时上方可留高气窗/拱心装饰 | C8 `small_door_in_large_opening` |
| 门可选/排门过多 | 门不是必须的；同一个门洞并排 ≥5 扇单格门像栅栏/柜门，观感差 → 改敞开拱门/门廊、铁栅/闸门或自定义宽大双开大门 | C8 `door_row_overuse` |
| 对齐 | 门洞中心必须与所在拱门/大开口/拱窗中心对齐（偏差 >0.75 格即报警）：用 `shapes.grand_entrance(g, center=..., ...)` 居中生成，别把门放偏到一边 | C8 `door_misaligned_with_opening` |
| 走廊连续 | 入口净宽与走廊匹配：门宽 ≥ 走廊宽-1；主走廊 ≥3 格宽（推荐 4），主入口 ≥2 格宽（公共建筑建议 ≥3 或做大门）；禁止 4 格宽走廊配 1 格小门 | C8 `narrow_entrance` |
| 显眼度 | 主入口放主立面中轴/主路尽头，门前有 ≥3 格直线可视空间；有台阶/门廊/雨棚/灯/旗帜/招牌更好 | C8 `hidden_entrance_unmarked` |
| 角落入口 | **允许**做在拐角/侧边，但必须让它可被发现：门两侧或附近放灯（灯笼/火把/海晶灯等）、旗帜、招牌，或做台阶/门廊/拓宽入口 | C8 `hidden_entrance_unmarked` |
| 门本身 | 2 格高、上下成对同 facing/hinge/open；下方有实体地板；双开门用 `shapes.double_door` | C5 / C8 `door_floating` |
| 通畅 | 门前门后不能被家具/墙/装饰堵死；门洞全厚贯通 | C6/C8 `entrance_blocked` |

## 3. 玩家尺度与通行合理性

- 玩家碰撞箱 1×1.8：**站立需要支撑方块上方 2 格可通行**；门洞至少 2 高，主走廊净高 ≥3，主走廊净宽 ≥3（推荐 4）。
- 室内家具靠墙/成组布置，**不堵门、不堵楼梯口、不堵走廊**；楼梯口前后至少留 2×2 空地。
- 楼层之间必须有真实楼梯或梯子连接；不要“二层只能跳/飞/钻缝”。
- 每层、每个主要房间都要能从室外主入口走通（C3 空气连通 + C6 玩家尺度可达）；C6 目标点要覆盖：入口、每层楼梯顶、各层主要房间。
- 用 `audit.walkability_audit(g, seeds=[室外主入口脚部坐标], targets=[各层目标脚部坐标])`，`unreached` 必须为 0。

## 4. 审美提升：跨 AI 的 10 维评分表（E8）

审美不能只靠“感觉”，也不能只靠“审计通过”，更不能只靠模型自评。交付前必须填写 E8 评分表：10 个维度各 1–5 分，**每项必须写具体证据**（用了什么方块/函数/位置/数量），**单项 ≥3、均分 ≥4.0**；同时必须传入 **E9 客观几何审计结果 `building_report`** 做交叉核对：`audit.aesthetic_rubric(g, scores, evidence, building_report=geo)`。若客观指标显示仍有方盒建筑/平立面/克隆建筑，E8 直接不通过且自评高分会被判为矛盾；闸门 G7 会同时核对分数、证据与客观指标。

| 维度 | 1–2 分（不合格） | 3 分（及格） | 4–5 分（优秀） |
|---|---|---|---|
| `silhouette` 轮廓天际线 | 平顶方盒、无高点 | 有坡顶/塔尖 | 主次高点错落、收分/退台、地标焦点 |
| `massing` 体量组合 | 单一盒子 | 主体+附属 | 翼楼/角楼/门廊/退台/庭院/多体量组合 |
| `facade_depth` 立面进深 | 平面墙贴色块 | 有窗框/腰线 | 勒脚、壁柱/扶壁、腰线、檐口、窗楣窗台、阳台，2–3 格凹凸 |
| `roof_artistry` 屋顶艺术 | 清一色直线三角顶 | 坡顶+烟囱/老虎窗 | 混合弧线坡顶/穹顶/圆锥/洋葱顶/重檐/尖塔 ≥2 种且比例协调 |
| `material_color` 材质配色 | 单一方块/杂乱高对比 | 有主次色 | 基调+点缀，深浅冷暖层次，材质统一有变化 |
| `window_rhythm` 窗与母题 | 整面等距复制方窗 | 分组有节奏 | 拱窗/玫瑰窗/圆窗/窗花/壁龛/柱式等统一母题，有变化 |
| `interior_richness` 室内陈设 | 空房 | 少量家具/灯 | 按功能主题布置家具/灯/织物/植物/器物，有生活感 |
| `site_integration` 场地融合 | 孤立方盒平台放草坪 | 有铺装/小径 | 顺应环带/弧线/地形，台地/挡土墙/台阶/坡道/露台/花坛/绿化衔接 |
| `circulation_clarity` 通行合理性 | 假楼梯/小门大拱/窄门/藏入口 | 能用但生硬 | 真楼梯宽净空好、入口比例协调显眼、走廊连续（C6/C7/C8 全过） |
| `originality_detail` 原创与细节 | 复制粘贴/无细节 | 有装饰 | 独特设计记忆点、重点部位细节丰富、母题统一、不照搬 |

**两轮迭代法（必须执行）**：
1. **第一轮·合理性**：生成后跑 C6/C7/C8；任何 FAIL（假楼梯、净空不足、小门大拱、窄门、无标识暗角入口）先修到 0。
2. **第二轮·审美**：填 E8，找出最低分的 2 项，用具体改造提升（加圆塔/穹顶/门廊/凸窗/拱窗/材质层次/室内陈设/场地融合），重跑全链；再填 E8 记录改进前后证据。`E5` detail 要写明两轮各改了什么。

## 4.5 确定性去方盒化审计：体量造型与重复度（E9）

E8 自评可能“自我感觉良好”，所以新增**确定性几何审计 E9**（`audit.building_audit(g, buildings)`），直接量每栋主建筑：

```python
geo = audit.building_audit(g, {
    # 名称: (x0, x1, y0, y1, z0, z1) —— bbox 紧贴该建筑自身，y0 取建筑自己的地基/地板层，
    # 不要把周围地形/广场/草坪包进来（否则 footprint 会变成整块矩形）；必要时用 footprint_y=(lo,hi)
    "主殿": (20, 70, 5, 55, 30, 100),
    "图书馆": (80, 120, 5, 40, 30, 80),
})
ar.check("体量造型与重复度（去方盒化硬指标）", geo["ok"], f"...", data=geo, check_id="E9")
rubric = audit.aesthetic_rubric(g, scores, evidence, building_report=geo)
```

每栋主建筑计算：
- `rect_ratio` = footprint 面积 / 轴对齐外接矩形面积（footprint 为 bbox 内非空气柱的并集并填充内部空洞，所以十字/L/U/圆塔的墙圈能读成对应形状）；
- `corners` = footprint 占据外接矩形 4 个角点的数量（0–4）；
- **footprint 提取**：bbox 内非空气柱先取**最大 4-连通分量**（自动排除 bbox 里混入的树、路灯、道路等周边装饰），再填内部空洞。
- **`boxy` 判定**：`(rect_ratio ≥ 0.90 且 corners ≥ 3)` 或 `rect_ratio ≥ 0.97` → `boxy_footprint`。纯长方体/几乎占满外接矩形的建筑直接 FAIL；L/U/T/十字/八角/切角/圆弧/带真实凸出体量的建筑可通过。
- **`boxy_core` 核心体量判定（防角塔/凸窗作弊）**：对 footprint 做形态学开运算（腐蚀+膨胀，方形结构半径 `r = min(12, max(3, round(0.18×外接矩形短边)))`，若结果太小则自动减小 r），把角塔、凸窗、小门廊等**窄小附属体量剥离**；若剩下的核心 footprint 仍近似纯矩形（`(core_rect_ratio≥0.95 且 core_corners≥3)` 或 `core_rect_ratio≥0.985`）→ `boxy_core` FAIL。也就是说：**长方形主体 + 四角圆塔/凸窗/小门廊不算去方盒化**，主体本身必须改成 L/U/T/十字/八角/切角/圆弧或带真实翼楼/半圆后殿的平面，屋顶/体量随之变化；正常 L/U/T/十字/八角/圆厅等核心形状经开运算后仍保持非矩形（实测核心矩形度 0.62–0.89），可以通过。
- **`facade_depth` / `flat_wall`**：在 20%–80% 高度带内，对四个方向只量**墙面中段 60%（20%–80%）** 的外墙最外缘坐标变化范围（避免角塔/端部凸出把平墙的进深“刷高”）；`< 2` → `flat_facade`。另外量每面墙在该高度带内**最长连续同一外缘坐标的格数** `flat_wall_run`：**任一侧面连续 ≥ 40 格完全无进退** → `flat_wall` FAIL（正常 L/U 翼楼侧墙通常只有 18–26 格，不会误伤；47/70 格级的大白墙会被直接拦住）。超平墙面必须用壁柱/扶壁/凸窗/门廊/阳台/窗框/退台每隔 4–6 格做 2–3 格进深打破。
- **`repetitive_building_shape`**：两栋主建筑的归一化 footprint（12×12）IoU ≥ 0.90 → 判定为同一方盒模板克隆，FAIL。
- `main_buildings == 0`（没登记主建筑）也 FAIL；小棚屋/附属小构筑物可不登记，但每栋主要建筑必须登记。

**修复工具（`mcgen.curves` + `mcgen.shapes`）**：
- 非矩形平面偏移：`curves.l_shape_offsets`、`u_shape_offsets`、`t_shape_offsets`、`cross_offsets`、`octagon_offsets`、`rect_offsets`；
- 用平面生成地板/墙：`shapes.footprint_floor(g, offsets, ox, oz, y, material)`、`shapes.footprint_walls(g, offsets, ox, oz, y0, y1, material, thickness=1)`；
- 屋顶：`shapes.gable_roof(...)`（双坡）、`shapes.hip_roof(...)`（四坡/攒尖）、已有 `curves.cylinder/cone_roof/dome/layered_dome`；
- 立面凹凸：`shapes.bay_window(g, x, y0, z, side, width, depth, height, wall_material, glass_material)`（凸窗）、`shapes.stepped_terrace(...)`（退台）；
- 每栋主建筑至少换一种平面形态/屋顶形式，不要多栋共用同一矩形模板换色。

**E8 交叉核对**：`aesthetic_rubric(..., building_report=geo)` 要求 `objective_ok`（主建筑 ≥1、boxy=0、flat_facade=0、repetitive_pairs=0）且自评不得与客观矛盾（如 boxy>0 却给 massing/silhouette ≥4，flat_facade>0 却给 facade_depth ≥4，repetitive>0 却给 originality_detail ≥4）；否则 E8 `ok=False`、`inconsistencies` 列出矛盾。闸门 G7 校验 E8 的 `objective` 数据，G8 校验 E9 数据（problems=0、boxy/flat/repetitive=0、buildings 非空）。

## 4.6 建筑密度与数量审计（E10）：在允许范围内尽量做建筑

场地饱满不能只靠草坪、广场、树木和几栋大房子。新增 `audit.building_density_audit(g, buildings, allowed_mask=None)`：
- **可建陆地**：默认取所有“有非空气方块的列”（浮岛/山地自然形成陆地轮廓，不依赖单一 ground_y；也可传 `allowed_mask` (X,Z) 布尔掩码限定用户设想的可建范围，例如只允许环带）。用户结构硬约束优先。
- **建筑占地率** `built_ratio` = 登记建筑的 footprint 并集 / 可建陆地面积，**目标 ≥ 0.30（推荐 ≥0.40）**；**主建筑数量** `building_count ≥ min_buildings`，`land_area<4000` 时最少 1 栋，否则 `max(3, round(land_area / 12000))`（约每 1.2 万格陆地至少 1 栋主建筑）。
- 不达标报 `buildings_too_sparse` / `too_few_buildings`：在用户设想允许范围内继续增加**真实建筑体量**——配楼、殿堂、学院、工坊、仓房、民居、塔楼、门楼、亭阁、天文台、图书馆、商店、码头仓等，并让每栋形态不同（同时满足 E9）；不要只用空草坪/大广场/树林占满剩余土地。
- 返回 `{ok, problems, land_area, built_area, built_ratio, target_built_ratio, shortfall_area, building_count, min_buildings, missing_buildings, density_per_10k, samples}`。闸门 G9 校验 E10 数据（ok、problems=0、built_ratio≥target、building_count≥min_buildings）。

```python
dens = audit.building_density_audit(g, buildings, allowed_mask=None)  # allowed_mask 可选
ar.check("建筑密度与数量（允许范围内尽量做建筑）", dens["ok"], f"建筑占地率 {dens['built_ratio']:.1%}，主建筑 {dens['building_count']} 栋（至少 {dens['min_buildings']}）", data=dens, check_id="E10")
```

## 5. 透视预览：像玩家一样看自己的建筑

平面/立面/剖面看不出“走进屋里楼梯能不能上、门是不是太小、走廊是不是压抑”。生成后用 `render.render_perspective` 渲染至少 3 张室内/入口视角（近似配色，非游戏截图），用 `read_image` 亲自看：

```python
from mcgen import render
render.render_perspective(g, "预览/透视_入口.png", eye=(16.5, 6.7, 1.5), target=(16.5, 7.6, 16.0), width=640, height=400)
render.render_perspective(g, "预览/透视_室内楼梯.png", eye=(9.5, 6.7, 14.5), target=(15.5, 8.8, 14.5), width=640, height=400)
render.render_perspective(g, "预览/透视_大厅.png", eye=(22.5, 6.7, 11.5), target=(12.5, 7.6, 20.5), width=640, height=400)
```

- `eye`/`target` 用方块世界坐标（方块 `(x,y,z)` 占 `[x,x+1)×[y,y+1)×[z,z+1)`）；站在地面 `y=5` 时眼睛约 `y=6.6`。
- 看什么：楼梯是不是真台阶（不是实心楔形）、净空够不够、门/拱门比例、入口是否显眼、走廊是否连续、室内是否空旷/过挤、配色材质是否协调。发现问题立刻改并重跑。
- 透视预览是离线近似渲染，不显示精准纹理与朝向，朝向仍由 C5 保证；未知方块渲染为品红，用 `render.missing_colors` 补色。

## 6. 常见翻车 → 修法速查

| 现象 | 审计编号 | 修法 |
|---|---|---|
| 第三张图式实心阶梯墙/假楼梯 | C7 `solid_wedge_stair` | 删掉实心楔形，改用 `shapes.staircase`；仅装饰台地才 `allow_solid_wedges` |
| 楼梯被楼板/天花板压住，玩家进不去 | C7 `stair_headroom` / C6 unreached | 楼梯井开洞（上层平台挖掉楼梯投影范围），每级上方留 2 格空气 |
| 楼梯 1 格宽/无平台/悬空 | C7 `stair_too_narrow`/`stair_no_landing`/`stair_unsupported` | 加宽到 ≥3（服务 ≥2）、`landing_depth≥1`、`support=` 梯梁 |
| 大拱门底下两扇小门 | C8 `small_door_in_large_opening` | `shapes.double_door(count=开口宽度)` 或留空做敞开拱门/门廊，或上部填窗棂雕饰 |
| 宽走廊配窄入口 | C8 `narrow_entrance` | 入口加宽到 ≥走廊宽-1，或改双开门/宽大拱门/敞开门廊（不要排一排小门） |
| 入口藏在犄角旮旯没人看得见 | C8 `hidden_entrance_unmarked` | 角落入口保留也行：加灯/灯笼/旗帜/招牌/门廊台阶；最好主入口居中显眼 |
| 火柴盒/长方形方盒房子反复出现、加角塔后仍显方正、大片平墙 | E9 `boxy_footprint` / `boxy_core` / `flat_facade` / `flat_wall` / `repetitive_building_shape` | 每栋主建筑登记 bbox 跑 `building_audit`；**主体核心**改用 L/U/T/十字/八角/圆弧平面或真实翼楼（不要只靠四角圆塔/凸窗给方盒贴装饰）；立面中段做 ≥2 格进深（壁柱/扶壁/窗框/门廊/阳台/退台）；多栋不要共用同一矩形模板 |
| 5 扇以上单格门并排像栅栏 | C8 `door_row_overuse` | 宽大拱门/门廊改敞开（`gate="open"`）或铁栅/闸门（`gate="bars"`）或自定义宽大双开大门；门是可选的，由设计判断 |
| 建筑太少、空地多只做草坪广场 | E10 `buildings_too_sparse` / `too_few_buildings` | 在用户设想允许范围内增加配楼/殿堂/学院/工坊/仓房/民居/塔楼/亭阁/天文台/图书馆/商店/码头仓等真实建筑，提高建筑占地率到 ≥30%（推荐 ≥40%）、主建筑数达 min_buildings；`allowed_mask` 可限定允许范围 |
| 火柴盒房子、审美差 | E8/E9 | 按 design-guide 第 9/13/14 节与本文第 4.5 节：先过 E9 硬指标，再填 E8 并传 building_report；曲线体量、多样屋顶、立面线脚、材质配色、室内外陈设、场地融合 |
| 门/床/高花/柱轴朝向错 | C5 | 用 `mcgen.shapes` 助手生成 |
| 桌子/地面上方飘着方块、地毯、蜡烛 | B5 `floating_component` | 摆件放到桌面/地面/台面上；吊灯用灯笼或链条连到天花板；删除无支撑的漂浮装饰 |
| 小门塞在大拱窗/玻璃拱门下、门偏在拱门一边 | C8 `small_door_in_large_opening` / `door_misaligned_with_opening` | 用 `shapes.grand_entrance(center=...)` 居中生成敞开拱门/铁栅闸门/协调的大门（门可选，宽门默认敞开）；或填拱上部窗棂雕饰；确保门与拱中心对齐 |
| 浮空岛被误报悬空 | B5 `floating_structure_undeclared` | 用户同意的浮空结构用 `allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...]` 或 `allow_ungrounded_large=True` 显式声明并在 detail 说明 |

## 7. 一键自检模板

```python
ar = audit.AuditReport("XX建筑 结构审计", str(lite.resolve()), rep["sha256"])
...
# C5 朝向（必须 0）
orient = audit.orientation_audit(g)
ar.check("朝向与配对一致性", orient["problems"] == 0, f"...", data=orient, check_id="C5")
# C6 玩家尺度可达（种子=室外入口脚部坐标；目标=各层/各房间脚部坐标）
walk = audit.walkability_audit(g, seeds=[(16, 5, 8)], targets=[(18, 11, 14), (22, 11, 18)])
ar.check("玩家尺度可达性", walk["unreached"] == 0, f"...", data=walk, check_id="C6")
# C7 楼梯真实性（必须 0；装饰实心台地用 allow_solid_wedges 显式登记并说明）
stairs = audit.stair_audit(g)
ar.check("楼梯真实性", stairs["problems"] == 0, f"...", data=stairs, check_id="C7")
# C8 入口比例/连续性/显眼度（必须 0）
ent = audit.entrance_audit(g)
ar.check("入口合理性", ent["problems"] == 0, f"...", data=ent, check_id="C8")
# E9 体量造型与重复度（确定性硬指标：主建筑非方盒、立面进深>=2、无克隆平面）
geo = audit.building_audit(g, {"主殿": (20, 70, 5, 55, 30, 100), "图书馆": (80, 120, 5, 40, 30, 80)})
ar.check("体量造型与重复度", geo["ok"], f"方盒={geo['boxy_buildings']} 平立面={geo['flat_facade_buildings']} 重复对={geo['repetitive_pairs']}", data=geo, check_id="E9")
# E10 建筑密度与数量（允许范围内尽量做建筑）
dens = audit.building_density_audit(g, buildings)  # 可传 allowed_mask 限定用户允许区域
ar.check("建筑密度与数量", dens["ok"], f"占地率 {dens['built_ratio']:.1%} 主建筑 {dens['building_count']} 栋", data=dens, check_id="E10")
# E8 审美评分表（10 维，每项 1-5 分 + 具体证据，均分>=4.0 单项>=3；必须传 building_report 交叉核对）
rubric = audit.aesthetic_rubric(g, scores, evidence, building_report=geo)
ar.check("审美评分表", rubric["ok"], f"均分 {rubric['average']} 最低 {rubric['min_score']} objective={rubric['objective_ok']}", data=rubric, check_id="E8")
```

闸门默认必备编号：`A1 B1 B3 B5 C5 C6 C7 C8 E5 E6 E7 E8 E9 E10`（有室内加 `C3`，有水/熔岩加 `D1`）；G7 校验 E8 分数/证据/objective 交叉核对，G8 校验 E9 几何指标，G9 校验 E10 建筑占地率与数量。
