# mcgen 工具库 API

位于技能基目录 `scripts/mcgen/`。生成脚本里先加入导入路径：

```python
import sys
sys.path.insert(0, r"<技能基目录>/scripts")
    from mcgen import Grid, validate_litematic, audit, render, shapes
```

依赖：Python 3.10+、numpy；渲染需 Pillow。`audit.flood_from_seeds` 有 scipy 时自动加速，没有时用纯 Python BFS（只把小的可通行集合传入即可）。

## Grid（体素网格）

```python
g = Grid(X, Y, Z)                 # 形状 (Y, X, Z)，y=0 为底层；palette[0] 固定 minecraft:air
g.put(x, y, z, "oak_planks")      # 单格；越界抛 IndexError；skip_out_of_bounds=True 可忽略越界
g.fill(x0, x1, y0, y1, z0, z1, "stone_bricks")   # 闭区间盒子，坐标顺序任意；越界抛 ValueError，clip=True 裁剪
g.clear(x0, x1, y0, y1, z0, z1)   # = fill(..., "minecraft:air")
g.get(x, y, z) -> "minecraft:stone"
g.count("oak_planks") -> int
g.bbox() -> {"min": (x,y,z), "max": (x,y,z)} | None
g.stats() -> {"size": (X,Y,Z), "volume": N, "palette_states": P, "air": ..., "non_air": ...,
              "bbox": ..., "counts_by_state": {"minecraft:...": n, ...}}
g.save("out.litematic", name="My Building", author="", description="原创设计",
       data_version=5023, region_name="main")   # 返回 save 统计（含 sha256）
g2 = Grid.from_litematic("out.litematic")       # 读回（单区域）
```

- 方块状态写法：`"stone"` 等价 `"minecraft:stone"`；带属性：`"water[level=0]"`、`"oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]"`，属性按 key 排序规范化。完整方块、形状方块、红石/家具、植被与流体都可写入，语汇见 `block-palette.md`。
- 调色板随 `put/fill` 自动扩充（最多 65535 个状态）。`g.palette` 是列表，`g.blocks` 是 `(Y,X,Z)` 的索引数组（uint16）。
- 内存：1 亿格约 400 MB（uint16×体素，Y×X×Z）。超大结构注意分块设计、及时 `del` 中间数组。

## 写出 / 读取 / 校验

```python
write_litematic(path, blocks, palette, *, name="Untitled", author="", description="",
                data_version, version=7, sub_version=1, region_name="main",
                position=(0,0,0), time_created_ms=None, gzip_level=6, progress=None) -> dict
read_litematic(path, decode=True) -> dict
validate_litematic(path, *, data_version=None, expected_size=(X,Y,Z)) -> dict
```

- `validate_litematic` 返回 `{"ok", "errors", "warnings", "sha256", "enclosing_size", "summary": {...}}`；`summary.regions.<name>.counts_by_state` 含空气计数（与 `Grid.stats()["counts_by_state"]` 比较时去掉 `minecraft:air`）。
- 命令行：`python scripts/validate_litematic.py out.litematic --data-version 5023 --size X,Y,Z --save format_report.json`（exit 0 通过）。
- 记住 `palette[0]` 必须是 `minecraft:air`；空气也写入位流；索引顺序 x 最快、其次 z、最后 y。

## 审计原语（`mcgen.audit`）

```python
audit.mask_for_states(g, ["minecraft:air"])          # 全状态精确匹配 → bool mask (Y,X,Z)
audit.solid_mask(g, extra_non_solid=())              # 非空气、非流体 → bool mask
audit.box_mask(g, x0, x1, y0, y1, z0, z1)            # 盒选 mask（自动裁剪）

audit.foundation_audit(g, mask, solid=None) -> {
  "columns", "supported", "unsupported", "max_gap", "no_floor", "samples", "unsupported_columns"}
# 每个含 mask 的 (x,z) 列：最低格在 y=0 或正下方 solid → 支承；否则记 unsupported。

audit.support_audit(g, target_mask, solid=None) -> {"cells", "unsupported", "samples"}
# target_mask 的每一格正下方必须是 solid（y=0 视为落地）。用于屋顶/出檐/挑台/斗拱落脚。

audit.water_containment_audit(g) -> {"water_cells", "leaks", "samples"}
# 每个水格的水平四邻与下方为 solid 或水；网格边界算开放 → 泄漏。

audit.fluid_containment_audit(g, fluid_bases=("minecraft:water", "minecraft:lava"))
# 水/熔岩等流体格的水平四邻与下方为 solid 或流体；返回 {"fluid_cells","by_type","leaks","samples"}。

audit.base_counts(g) -> {"minecraft:oak_stairs": n, ...}
# 按 base 名聚合计数（忽略属性），可用于 E5 精美度证据：统计用了多少形状方块/灯具/植被/流体。

audit.orientation_audit(g, allow=()) -> {
  "doors_checked", "beds_checked", "plants_checked", "stairs_checked",
  "problems", "samples": [{"kind","pos","detail"}, ...] }
# C5 朝向与配对审计：楼梯 facing 与几何一致性（bottom: facing 方向同层或上一层有实体/楼梯/平台；
# top: 同层或下一层）、门 lower/upper 配对与属性一致、床 foot/head 沿 facing 相邻、高花上下配对、
# 状态属性写全。problems 必须为 0；allow=[(x,y,z), ...] 豁免故意装饰朝向。

audit.coverage_audit(g, ground_y=None) -> {
  "ground_y", "ground_cells", "ground_non_air", "ground_coverage",
  "above_ground_columns", "above_ground_coverage", "whole_columns", "whole_coverage",
  "blank_ground_columns", "blank_ground_coverage", "non_air" }
# E7 场地饱满度：ground_y 缺省取非空气最多的层；above 为该层之上任意非空气的列。

audit.passable_mask(g) -> bool mask
# 玩家身体可占用的格（空气/门/开启的栅栏门/花草/地毯/火把等无碰撞方块；水可游过）。

audit.walkability_audit(g, seeds, targets=None, region=None, max_drop=3.0, max_step=1.0) -> {
  "nodes_total", "reachable_nodes", "seeds_used", "targets", "reached_targets", "unreached", "samples", "model" }
# C6 玩家尺度可达：1×1.8 玩家，站立需支撑上方 2 格可通行；0.5 台阶/楼梯可直接上，可跳 1 格、下 3 格；
# 门视为可开启；栅栏/墙/玻璃板/熔岩阻挡。seeds/targets 为脚部坐标 (x,y,z)（脚所在格）。
# region=(x0,x1,y0,y1,z0,z1) 可限定主通行区域以控耗时。unreached 必须为 0。

audit.stair_audit(g, allow_solid_wedges=()) -> {
  "stairs_checked", "flights_top", "width_histogram", "problems", "warnings",
  "samples", "warning_samples", "solid_wedges" }
# C7 楼梯真实性：每块楼梯下方支撑、上方 2 格净空、顶层同层平台、底层可站立地面、宽度（1 格问题/2 格警告）；
# 并检测顶盖下实心方块逐列 +1 的“实心阶梯状假楼梯”（solid_wedge_stair）。problems 必须为 0；
# 仅非通行装饰台地/看台/屋顶造型可用 allow_solid_wedges=[(x0,x1,y0,y1,z0,z1), ...] 显式豁免。

audit.attachment_audit(g, allow_floating_boxes=(), min_floating_size=32, allow_ungrounded_large=False) -> {
  "components", "grounded", "ungrounded_large", "allowed_floating", "problems", "samples", "ok" }
# B5 悬空/游离装饰审计：按 6 邻域连通分量检查所有非空气方块；未接地（未连到 y=0）且 <32 块的小分量
# 报 floating_component（如悬浮在桌面上方的方块/地毯/蜡烛）；未接地的 ≥32 块大分量报
# floating_structure_undeclared，用户同意的浮空岛用 allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...] 或
# allow_ungrounded_large=True 显式声明。problems 必须为 0。

audit.entrance_audit(g, allow=()) -> {
  "doors_checked", "clusters", "problems", "samples", "entrances": [
    {"door","width","height","opening":[w,h],"corridor_width","visibility","hidden","marked"}, ... ] }
# C8 入口比例/对齐/连续性/显眼度：small_door_in_large_opening（大拱门/大开口/大拱窗含玻璃填充下塞小门）、
# door_misaligned_with_opening（门中心与拱门/开口/拱窗中心偏移 >0.75 格）、narrow_entrance（宽走廊窄入口）、
# hidden_entrance_unmarked（暗角入口且 3 格内无灯/旗帜/招牌）、door_row_overuse（同一门洞并排 >=5 扇
# 单格门像栅栏/柜门；门是可选的，宽大拱门/门廊优先 gate="open"/"bars"）、entrance_blocked、door_floating。
# problems 必须为 0；纯装饰门用 allow=[(x,y,z)...] 跳过；不要求必须有门。

audit.design_metrics(g) -> {"non_air","palette_states","distinct_base_blocks","stairs_blocks","slabs","walls",
  "fences_panes_bars","doors","trapdoors","glass","light_blocks","plants","fluids"}
# E8 客观语汇统计（形状方块/灯具/植被/流体数量），供审美评分证据引用。

audit.building_audit(g, buildings) -> {
  "ok", "main_buildings", "non_rect_buildings", "boxy_buildings", "flat_facade_buildings",
  "repetitive_pairs", "problems", "samples", "buildings": [
    {"name","box","footprint_area","bbox_area","rect_ratio","corners","boxy",
     "facade_depth","flat_facade","height","roof_height_range"}...], "pairs": [...] }
# E9 体量造型与重复度确定性审计：buildings = {名称: (x0,x1,y0,y1,z0,z1)} 或
# [{"name":..., "box":(...), "footprint_y":(lo,hi)|int}]。bbox 紧贴该建筑自身（y0 取建筑自己的
# 地基/地板层，不含周围地形/广场/草坪；否则 footprint 会包含地面变矩形）。footprint 为 bbox 内
# footprint：bbox 内非空气柱取最大 4-连通分量（排除周边树/路灯/道路）再填洞；rect_ratio=面积/外接矩形面积；
# corners=占外接矩形 4 角数量；
# boxy_footprint：面积>=16 且 ((rect_ratio>=0.90 且 corners>=3) 或 rect_ratio>=0.97)；
# boxy_core：形态学开运算（r=min(12,max(3,round(0.18*外接矩形短边)))，结果过小则降 r）剥离角塔/凸窗/小门廊后，
#             核心 footprint 仍满足 (core_rect_ratio>=0.95 且 core_corners>=3) 或 core_rect_ratio>=0.985；
#             返回 core_radius/core_area/core_rect_ratio/core_corners/core_boxy；boxy = boxy_footprint or boxy_core；
# flat_facade：20%–80% 高度带内四面墙【中段 60% (20%..80%)】外墙最外缘坐标变化范围 max<2（facade_depths）；
# flat_wall：每面墙在该高度带内最长连续同一外缘坐标 >=40 格（flat_wall_run）→ 超长平直大墙面，方盒感主要来源；
#             返回 flat_wall_run/flat_wall；flat_facade_buildings 统计 flat_facade 或 flat_wall；
# repetitive_building_shape：两栋归一化 footprint(12x12) IoU>=0.90。
#
# audit.building_density_audit(g, buildings, allowed_mask=None) -> {
#   "ok","problems","ground_y","land_area","built_area","built_ratio","target_built_ratio",
#   "shortfall_area","building_count","min_buildings","missing_buildings","density_per_10k","samples" }
# E10 建筑密度与数量：可建陆地默认=所有有非空气方块的列（浮岛/山地按实际占用列；allowed_mask (X,Z) 可限定用户允许范围）；
# 建筑 footprint 并集 / 可建陆地 >= 0.30（推荐 0.40）；主建筑数 >= min_buildings（land<4000 时 1，否则 max(3,round(land/12000))）。
# 不达标报 buildings_too_sparse / too_few_buildings：在用户允许范围内继续增加真实建筑（不要只用草坪/广场/树占满）。
# ok 要求 problems==0 且至少登记 1 栋主建筑。

audit.aesthetic_rubric(g, scores, evidence, *, building_report=None, min_score=3, min_average=4.0) -> {
  "ok", "scores", "evidence", "average", "min_score", "min_score_required", "min_average",
  "missing", "invalid", "objective", "objective_ok", "inconsistencies", "dimensions", "design_metrics" }
# E8 审美评分表：10 维 silhouette/massing/facade_depth/roof_artistry/material_color/window_rhythm/
# interior_richness/site_integration/circulation_clarity/originality_detail，各 1-5 分且必须写具体证据；
# 必须传 building_report=building_audit(...) 结果做客观交叉核对：objective_ok 要求主建筑>=1、
# boxy=0、flat_facade=0、repetitive=0；且自评不得矛盾（boxy>0 却 massing/silhouette>=4、
# flat_facade>0 却 facade_depth>=4、repetitive>0 却 originality_detail>=4 → 不通过）。
# 通过条件：十维齐全、每项有证据、单项 >= min_score(3)、均分 >= min_average(4.0)、objective_ok 且无矛盾。

reached = audit.flood_from_seeds(g, seeds, passable=None)   # bool mask，可通行格
#   seeds: [(x,y,z), ...] 或 bool mask（需在 passable 内）
#   passable: bool mask 或状态列表；None = 所有非 solid 格（空气+流体）
audit.reach_summary(reached, targets_mask) -> {"targets", "reached", "unreached", "samples"}
```

`audit.AuditReport("标题", file=..., sha256=...)`：`rep.check(name, ok, detail="", data=None, check_id=None)`、`rep.ok`、`rep.passed`、`rep.save("audit_report.json")`、`rep.print_summary()`。

审计写法示例：

```python
ar = audit.AuditReport("My Building audit", str(lite.resolve()), fmt["sha256"])
house = audit.box_mask(g, 7, 25, 4, 10, 9, 23) & (g.blocks != 0)
fnd = audit.foundation_audit(g, house)
ar.check("B1 foundation grounded", fnd["unsupported"] == 0,
         f"{fnd['columns']} columns, unsupported={fnd['unsupported']}", check_id="B1")
roof = audit.mask_for_states(g, ["oak_planks", "dark_oak_planks"]) & audit.box_mask(g, 7, 25, 12, 18, 9, 23)
sup = audit.support_audit(g, roof)
ar.check("B3 roof supported", sup["unsupported"] == 0, f"unsupported={sup['unsupported']}", check_id="B3")
wat = audit.water_containment_audit(g)
ar.check("D1 water contained", wat["leaks"] == 0, f"{wat['water_cells']} cells, leaks={wat['leaks']}", check_id="D1")
air = audit.mask_for_states(g, ["minecraft:air"])
reached = audit.flood_from_seeds(g, [(16, 5, 8), (16, 6, 8)], passable=air)
rs = audit.reach_summary(reached, audit.box_mask(g, 8, 24, 5, 6, 10, 22) & air)
ar.check("C3 reachable", rs["unreached"] == 0, f"{rs['reached']}/{rs['targets']}", check_id="C3")
report = ar.save(outdir / "audit_report.json")
```

门洞/楼梯净空/逐层可达等“体量专属”检查用 `box_mask` + `mask_for_states` + `flood_from_seeds` 组合，或自行遍历坐标（如逐行验证门洞空气、逐踏步检查上方净空）。

## 朝向安全助手（`mcgen.shapes`）——朝向敏感方块必须用它

```python
from mcgen import shapes
shapes.stairs(g, x, y, z, "quartz", "east")            # bottom 楼梯，facing=上坡/高侧方向
shapes.stair_flight(g, x, y, z, "north", steps=12, base="stone_brick", across="x", width=3)
shapes.slab(g, x, y, z, "smooth_quartz", kind="top")
shapes.door(g, x, y, z, "spruce", "north", hinge="left", open=False)   # 自动放 lower+upper
shapes.trapdoor(g, x, y, z, "spruce", "north", half="top")
shapes.bed(g, x, y, z, "red", "east")                  # 脚在 (x,y,z)，头在 +facing 相邻
shapes.tall_plant(g, x, y, z, "sunflower")             # lower+upper 成对
shapes.pillar(g, x, z, y0, y1, "oak_log")              # 竖直 axis=y
shapes.axis_fill(g, x0, x1, y0, y1, z0, z1, "chain", "z")  # 南北向吊索 axis=z
```

- 状态字符串构造器：`stair_state(base, toward, half="bottom", shape="straight", waterlogged=False)`、`slab_state(base, kind="bottom", waterlogged=False)`、`door_state(base, facing, half=..., hinge=..., open=..., powered=..., waterlogged=...)`、`trapdoor_state(base, facing="north", half="top", ...)`、`bed_state(base, facing, part="foot")`、`axis_state(base, axis="y", waterlogged=None)`。
- `toward` 对 bottom 楼梯是**上坡方向**（north=-Z/south=+Z/west=-X/east=+X）；`stair_flight` 每步沿 toward 前进 1 格并 +1 y，全部 facing=toward。U 形/镜像双跑分别调用并传各自的朝向。
- 圆环/弧形屋檐楼梯：`shapes.stairs_toward_point(g, x, y, z, base, px, pz, half="bottom", shape="straight")` 让 facing 自动指向点 (px,pz)（传圆心即朝内/上坡）；`shapes.toward_vector(dx,dz)` 返回最近基本方向。
- 其他朝向类（告示牌 rotation、铁轨 shape、铁砧/避雷针/末地烛 facing 等）按 `block-palette.md` 写全属性，并跑 `orientation_audit`（C5）。

### 建筑合理性助手（`mcgen.shapes`）

```python
# 真楼梯（C6/C7 合规）：steps 级、width 宽、朝 toward 上升；support=阶梯状梯梁；landing_depth>0 顶部平台；
# clear_headroom=True 自动清出每级上方 2 格净空（上层楼板需预先在楼梯投影处开洞）；railings=True 两侧扶手
shapes.staircase(g, x, y, z, "east", steps=6, width=3, base="oak",
                 support="stone_bricks", landing_depth=1, landing_base="oak_planks",
                 railings=False, clear_headroom=True)
# 拱门洞（axis='x' 沿 x 展开、厚度沿 z；axis='z' 反之）；fill=None 清成空气，可传玻璃等填充
shapes.archway(g, x0, y0, z0, width=5, height=6, axis="x", depth=2, style="pointed", fill=None)
# 同宽多扇门（默认 2 扇双开门；axis='x' 沿 x 并排）；注意宽门洞不建议排 5+ 扇单格门（C8 door_row_overuse）
shapes.double_door(g, x0, y0, z0, "dark_oak", facing="south", axis="x", count=2)
# 推荐：一步生成居中、比例协调的大门（拱门 + 可选的门/铁栅/敞开 + 可选门框）
# center 为沿墙轴线的几何中心（偶数宽传整数中心，奇数宽传半整数）；axis='x' 时 wall_coord 是 z；axis='z' 时 wall_coord 是 x
shapes.grand_entrance(g, center=15.0, y0=5, wall_coord=9, width=5, height=7,
                      axis="x", facing="south", style="pointed", frame_base="stone_bricks")
# gate: "auto"（<=2 门，否则 open——宽大拱门默认不放门）| "doors"（同宽多扇门，建议宽 2-4）|
#       "bars"/"portcullis"（下部铁栅/闸门）| "open"（敞开拱门/门廊，无门）
# 门是可选的：由你根据建筑用途与风格判断要不要门、放什么门；怎么好看怎么来。

# 非矩形体量助手（去方盒化 E9）：平面偏移 → 地板/墙 → 双坡/四坡屋顶/凸窗/退台
offs = curves.l_shape_offsets(20, 16, 8, 7, "ne")   # 也可 u_shape_offsets / t_shape_offsets / cross_offsets / octagon_offsets / rect_offsets
shapes.footprint_floor(g, offs, ox, oz, y_floor, "stone_bricks")
shapes.footprint_walls(g, offs, ox, oz, y_floor + 1, y_floor + 6, "oak_planks", thickness=1)
shapes.gable_roof(g, x0, x1, z0, z1, y_roof, "dark_oak_planks", ridge="x", trim_material="stone_bricks")
shapes.hip_roof(g, x0, x1, z0, z1, y_roof, "oxidized_copper")
shapes.bay_window(g, wall_x, y0, z_center, "east", width=5, depth=2, height=5, wall_material="oak_planks", glass_material="glass")
shapes.stepped_terrace(g, x0, x1, z0, z1, y_base, levels=4, material="stone_bricks", inset=1)
```

- `staircase` 返回 `{"stairs":[...], "landing":[...], "railings":[...]}`；梯梁只放每级正下方一块（阶梯状，不是实心三角墙），最低级依赖 y-1 的现有地面。
- 楼梯方向规则不变：bottom 楼梯 facing = 上坡方向；`staircase` 自动给每级正确 facing。U 形双跑分别调用。
- 门是可选的：宽大拱门/门廊可以做敞开通道（`gate="open"`，也是 `auto` 对宽门的选择），或铁栅/闸门（`gate="bars"`）、自定义宽大双开大门；不要机械并排 5+ 扇单格门（C8 `door_row_overuse`）；C8 只拦小门大拱/偏位/窄门/暗角/排门过多，不要求必须有门。详见 `references/architecture-rationality.md`。
- `footprint_walls` 返回边界 (dx,dz) 列表；`gable_roof` 每层按坡向收 1 格（可 `overhang=` 加出檐）；`hip_roof` 四面向内收；`bay_window` 会在墙上开洞并把凸窗接入室内（自动清出墙洞）；`stepped_terrace` 每层向内收 `inset` 格。

## 曲线造型助手（`mcgen.curves`）——去方盒化、拱窗、圆塔、穹顶

```python
from mcgen import shapes, curves
curves.disc_offsets(radius, center=(0, 0))          # 圆盘内 (dx,dz) 偏移列表
curves.cylinder(g, cx, cz, radius, y0, y1, material, hollow=False, wall=1, center=(0,0))
curves.cone_roof(g, cx, cz, radius, y_base, material, height, top=1, center=(0,0))
curves.dome(g, cx, cz, radius, y_base, material, height=None, center=(0,0))
curves.layered_dome(g, cx, cz, radii, y_base, material, center=(0,0), check_monotonic=True)
curves.arch_offsets(width, height, style="round"|"pointed"|"flat")  # [(dx,dy)]，dy=0 在底部
curves.annulus_offsets(inner_radius, outer_radius, center=(0, 0))   # 环带偏移
curves.arc_offsets(inner_radius, outer_radius, start_deg, end_deg, center=(0, 0))  # 环带扇区弧段
# 非矩形平面偏移（配合 shapes.footprint_floor / footprint_walls）：
curves.rect_offsets(width, depth)
curves.l_shape_offsets(width, depth, notch_w, notch_d, corner="ne"|"nw"|"se"|"sw")
curves.u_shape_offsets(width, depth, courtyard_w, courtyard_d, opening="north"|"south"|"west"|"east")
curves.t_shape_offsets(width, depth, stem_w, bar_d)
curves.cross_offsets(width, depth, arm_w, arm_d)
curves.octagon_offsets(width, depth, cut)
```

- `(cx,cz)` 是锚点方块列；`center=(0.5,0.5)` 可让偶数直径居中；半径单位格（格心距 ≤ radius+0.5）。
- `cylinder(hollow=True)` 生成空心圆塔（墙厚 `wall`），内部可放楼板/螺旋梯；`cone_roof` 逐层线性收小（圆锥/多边攒尖）；`dome` 按半球/椭球轮廓收小；`layered_dome` 自定义每层半径（洋葱顶/钟形顶/收腰顶），默认要求半径向上不增（自然受下方支承），向上变宽必须 `check_monotonic=False` 并另行补支承/专项审计。
- `arch_offsets` 用于清出或填充拱形窗/门；`disc_offsets` 可做圆形花坛、环形铺装、同心圆图案、环形屋檐。曲线造型后照常跑全套审计（新增体量纳入 B1/B3 等项目 mask）。
- `annulus_offsets`/`arc_offsets` 用于环形/弧形场地上的建筑与景观：弧形翼楼/回廊、扇形平台、环形花坛/台地、弧形柱廊、环形铺装；角度以俯视顺时针计，0°=东(+X)、90°=南(+Z)、180°=西(-X)、270°=北(-Z)，`start_deg == end_deg` 表示整个环。

## 大型结构分区（`scripts/split_litematic.py` / `mcgen.split`）

```bash
python <基目录>/scripts/split_litematic.py "out/天空之城_1024x256x1024.litematic" \
  --out "out/分区" --tile-size 256 --name "天空之城"
```

```python
from mcgen.split import split_litematic
manifest = split_litematic("out/大建筑.litematic", "out/分区", tile_size=(256, 256, 256),
                           name="大建筑", trim=True)
```

- 把单区域 `.litematic` 按 `tile_size`（整数或 X,Y,Z，默认 256）切成互不重叠的网格块；默认每块裁剪到自身非空气包围盒并只输出含方块的分区；逐块写出独立可校验的 `.litematic`（沿用源 DataVersion/作者/区域名），并校验、核对非空气总数与源文件一致。
- 输出 `<stem>_分区NN_X列[_Y层]-Z行_x起-止_y起-止_z起-止.litematic`、`分区清单.json`（`tiles[]`：`index/file/bounds/offset/size/non_air/sha256/palette_states/format_ok`）、`分区说明.md`（分区表+俯视位置示意图+放置方法）。
- `offset` 是分区在原结构坐标系中的最小角（相对原结构原点 `(0,0,0)`）；在 Litematica 中把每块放到对应 offset 即可拼回原结构。原主文件仍用于整体审计与 `review_gate`。

## 离线预览（`mcgen.render`）

```python
render.render_elevation(g, "front"|"back"|"left"|"right", "preview/front.png", colors=None, width=None)
render.render_top(g, "preview/top.png")
render.render_section(g, "preview/section_z16.png", axis="z", index=16)   # 或 axis="x"
render.render_all(g, "preview", prefix="", section_z=None) -> {"front":..., "right":..., "top":..., "section_z":...}
render.render_perspective(g, "预览/透视_入口.png", eye=(16.5, 6.7, 1.5), target=(16.5, 7.6, 16.0),
                          fov=70, width=640, height=400, max_dist=70, step=0.18)
```

- 近似配色（`render.HEX` 已扩充全 16 色家族与常见石材/木材/铜/灯具/植物，并对楼梯/台阶/墙/栅栏/门/玻璃板等形状方块自动回退到基材颜色；仍可按 base 名补充：`colors={"my_block": "#RRGGBB"}`）；未知方块渲染为品红 `#ff00ff`，用 `render.missing_colors(g.palette)` 查缺色（未知方块不计入 missing_colors 的已解析别名）。
- 输出 PNG，宽默认 ≤1800、高 ≤1600，NEAREST 放大。`render_all(g, "预览", section_z=...)` 生成中文文件名：`正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`，返回 `{"front":..., "right":..., "top":..., "section_z":...}`。
- **这是离线近似渲染，不是游戏内截图**；交付时必须如实说明。
- `render_perspective`：体素光线步进的第一人称近似透视预览（玻璃/水半透明、简单面向明暗、天空渐变），用来看清楼梯是否真台阶、净空、门/拱比例、入口是否显眼、走廊与室内空旷感；`eye`/`target` 为方块世界坐标（方块 `(x,y,z)` 占 `[x,x+1)×[y,y+1)×[z,z+1)`）。建议至少渲染入口、楼梯、大厅/走廊 3 张并用 `read_image` 查看。

## 交付审查闸门（`scripts/review_gate.py`）

```python
import sys
sys.path.insert(0, r"<技能基目录>/scripts")
from review_gate import run_gate

gate = run_gate("out/雪山城堡_200x120x300.litematic", data_version=5023, expected_size=(200, 120, 300),
                audit_path="out/审计报告.json", preview_dir="out/预览",
                out="out/交付审查报告.json", no_interior=False, require=["C1", "C2"])
print(gate["ok"], gate["failures"])
```

命令行：

```bash
python <基目录>/scripts/review_gate.py "out/雪山城堡_200x120x300.litematic" \
  --data-version 5023 --size 200,120,300 --audit out/审计报告.json --preview out/预览 \
  --out out/交付审查报告.json [--require C1,C2] [--no-interior]
```

闸门 G1–G9：格式有效；审计报告存在且 `ok=true` 全部检查通过；审计 `sha256` == 最终文件；必备编号 `A1`、`B1`、`B3`、`B5`、`C5`、`C6`、`C7`、`C8`、`E5`、`E6`、`E7`、`E8`、`E9`、`E10` 已 PASS（有水/熔岩自动要求 `D1`；默认要求 `C3`，`--no-interior` 可免；`--require` 追加 `C1`/`C2` 等）；预览目录至少 2 张 PNG；G7 独立核对 E8 评分表数据（10 维 scores 为 1–5 整数、evidence 非空、单项 ≥3、均分 ≥4.0）以及 objective 交叉核对（main_buildings≥1、boxy/flat/repetitive=0、objective_ok=true、inconsistencies 为空）；G8 核对 E9 几何审计数据（ok=true、problems=0、main_buildings≥1、boxy/flat/repetitive=0、buildings 非空）；G9 核对 E10 数据（ok=true、problems=0、built_ratio≥target、building_count≥min_buildings、land/built area>0）。退出码 0 = PASS。

## 轻量风格记忆（`scripts/style_memory.py`）

```bash
python <基目录>/scripts/style_memory.py list [--limit 8]           # 读取最近记忆（背景参考，不是默认推荐）
python <基目录>/scripts/style_memory.py remember --name "哥特式小教堂" --kind "教堂" \
  --tags "尖拱,玫瑰窗,飞扶壁" --palette "白石,铜绿,金" --notes "一句话特征" [--size "120x140x180"]
python <基目录>/scripts/style_memory.py forget [--name "..."] [--all]
```

- 默认优先存到 `~/.dsh/mc-builder/style-memory.json`（跨项目；沙箱不可写时自动回退到 `<cwd>/.dsh/mc-builder/style-memory.json`），可用环境变量 `MC_STYLE_MEMORY` 指定文件。读取时两个位置都看。
- 最多保留最近 24 条；每字段截断，避免膨胀。**记忆只作背景、用来保持多样性和避免重复，不作为默认推荐**；只有用户明确要求“按以前偏好/老样子”才重点参考。

## 附：可运行示例与脚手架

```bash
python <基目录>/scripts/example_house.py --out 示例输出   # 生成+校验+审计+渲染+闸门，应输出 DEMO OK 与 REVIEW GATE PASS
python <基目录>/scripts/scaffold.py ./my-project --name "雪山城堡" --size 200,120,300 --data-version 5023 [--no-interior]
python <基目录>/scripts/validate_litematic.py "out/雪山城堡_200x120x300.litematic" --data-version 5023 --size 200,120,300 --save out/格式校验报告.json
python <基目录>/scripts/review_gate.py "out/雪山城堡_200x120x300.litematic" --data-version 5023 --size 200,120,300 --audit out/审计报告.json --preview out/预览
```
