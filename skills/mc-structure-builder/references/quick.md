# 1.0 快速参考：只写设计和真实登记

在脚手架 build() 中用 `g.put(x,y,z,state)`、`g.fill(x0,x1,y0,y1,z0,z1,state)`、`g.clear(同六坐标)`，闭区间。不要修改技能。预设的首问始终是本次目标版本。

```python
# 可复用片段：重叠厅室自动合出连续室内、曲面屋顶、敞开门廊。地形先铺到地板层。
from mcgen.atelier import Bay, pavilion
hall = pavilion(g,'星厅',[Bay(23,20,10,16,11),Bay(36,20,7,11,6,True)],
                facing='south',ground_y=1)  # x,z,半径,檐高,顶高,是否穹顶
# 其他造型：curves.l_shape_offsets / cross_offsets / arc_offsets → shapes.footprint_floor / footprint_walls
# 底级坐标 + 每跑独立上坡方向；扶手占净宽外侧各一列。另留足起点、平台和楼板开口。
shapes.staircase(g,11,5,13,'east',6,3,'spruce',support='stone_bricks',railings=True)
# 宽拱默认敞开（>2），不要封死主通道；x 轴墙面，奇数宽用半整数中心
shapes.grand_entrance(g,center=15.5,y0=5,wall_coord=9,width=5,height=7,axis='x')
```

- `plan` 是普通字典，坐标均为原点相对格。`brief` 保持原提示与确认条件一致，报告只存其摘要；`origin` 原创/底稿与实际来源，`revision` 本轮真实改进。`ground_y` 主要地面顶块。
- `buildings` 每栋一个 `dict(name='星厅', box=[x0,x1,y0,y1,z0,z1], footprint_y=[下,上])`。box 从自己的基底到尖顶；footprint_y 取连续主体墙身，避开草地和出檐。`roofs` 是屋顶专用完整状态名列表，如 `['dark_prismarine','oxidized_copper']`，不要漏材质。`pavilion` 返回登记项，屋面材质见 `atelier.ROOFS`。
- `seeds` 单一起点，如 `[[16,5,3]]`；`targets` 列出每栋每层每厅实际站立的空气格 `[x,y,z]`，脚下地板在 y-1。`portals` 每栋至少一个入口全厚无阻挡范围（与 box 同顺序，净高≥2，例 `[[15,16,5,6,8,10]]`）。纯外观项目用 `--no-interior` 初始化，不伪造通行目标。
- `views` = `[[入口眼睛xyz,注视点xyz],[室内眼睛xyz,注视点xyz],[全景眼睛xyz,注视点xyz]]`，眼高约脚底+1.62。附加 `colors={'方块名':'#RRGGBB'}` 补未知颜色。`section_z` 指定剖面。
- 有直通礼仪轴时按实际坐标登记 `entry_axes=[dict(name='前庭到主殿',along='z',span=[8,30],feet_y=5,width=3,opening=[13,17],stripe=[27,'gold_block'])]`。此例沿 Z，从殿内穿过内外墙一直到前庭，门洞横向 X=13..17，中央净宽 3；标线在 Z=27 的地板上。`stripe` 仅在有清晰单线或对称边线时填，选不含同材料装饰的横截面。沿 X 时横向为 Z。平直段分别登记，转弯、台阶另按实际路线检查，禁止把终点截在内墙前。
- 约定园林逐区登记 `garden_zones=[dict(name='北坡林地',rect=[2,60,5,46],ground_y=8,trees=True)]`。rect 为 X起止、Z起止；不同标高分区，树阵填 `trees=True`。检查无树冠和大片裸草（≥1024 草格且≥90% 上方全空），并人工对照步道、树丛层次、藤架等清单。保留用户明确指定的空草坪、天然荒地或禁建区，不作为待绿化区。
- 可选 `allowed_mask` 布尔数组 `[X,Z]` 限定允许范围，不能为过审减掉可建空地。浮岛用 `floating=[box]` 和 `floating_reason`；屋檐等非通行楼梯只可单列 `ornaments=[[x,y,z],...]` 和 `ornament_reason`，不登记普通踏步。
- 新浮岛项目在 `plan` 增加 `floating_anchors=[[80,100,90],[270,100,90]]`，替换为每个获准独立岛体内部真实主干方块。桥连的主体视为同一六面连通体，许可箱须包含整组。离开 y=0 的独立组件必须有合法锚点且全在许可箱中。不能为脱落的尖顶、灯架或书架加锚点冒充岛；还要人工核对连接是否合理。
- 重要步行路径增加 `no_jump_routes=[dict(name='迎宾道',points=[[10,5,3],[10,5,12],[15,5,12]])]`。登记每个转折点，X/Z 整数、每段沿单轴、Y 实际脚高，半砖可用半格，直楼梯取高端。C10 逐格检查方向、上下不超过半格和头部净空，不允许绕路或涉水；仅查指定中心线，不替代 C6。弯梯、倒梯等需另核，不是游戏实测。旧项目未填两字段沿用旧版复算。
- 同题基准：上次认可的新版报告作 `python build.py --baseline 上次/审计报告.json --out 新目录`。基准不自动覆盖。旧项目无 plan，先补登记而非猜测位置。命令失败看 `审计报告.json` 对应编号和 samples，别整份读。特殊结构需项目专项复查。
