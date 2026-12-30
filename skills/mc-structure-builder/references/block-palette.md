# 全方块与流体语汇（block-palette）

本页说明 `.litematic` 调色板与 `mcgen.Grid` 支持的全部方块状态写法，以及在建筑中运用**形状方块、功能方块、植被与流体**时要注意的事。**不要拘束于完整方块**——楼梯、台阶、墙、栅栏、门、活板门、玻璃板、地毯、灯具、植被、水/熔岩都可以用。

> 版本前提：目标版本为 Minecraft 26.3（DataVersion 5023）/ Litematica v7.1。方块 ID 与属性名以目标版本为准；本包**尚未在游戏客户端实测**，新版本/换版本时必须先核对方块状态是否存在、属性名是否变化。

## 1. 状态字符串语法

`Grid.put/fill` 接受 `"name"`（自动补 `minecraft:`）或 `"name[prop=value,prop2=value2]"`；`Grid` 会按属性名排序规范化后去重写入调色板（`BlockStatePalette` 项为 `{Name, Properties}`）。调色板条目**无数量上限压力**（最多 65535 个状态），可以放心使用几十种方块。

```python
g.fill(x0, x1, y0, y1, z0, z1, "stone_bricks")
g.put(x, y, z, "oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
g.put(x, y, z, "water[level=0]")
g.put(x, y, z, "oak_leaves[persistent=true,distance=1,waterlogged=false]")  # 或直接 "oak_leaves"
```

- 属性值必须写全、写对（`true/false` 小写；方向 `north/south/east/west`；`half=top/bottom`；`type=top/bottom/double` 等）。
- 不确定的属性宁可不写（用默认状态）或改用完整方块；**写了不存在的属性会导致游戏内加载异常**。
- `mcgen` 的校验器能核对语法、属性去重、位流与计数，但**不能离线判断某个方块 ID/属性是否存在于目标版本**——A4 项需如实说明这一限制。

## 2. 完整方块（基础材质库，按类别）

- **石材/砌体**：`stone`、`smooth_stone`、`stone_bricks`、`mossy_stone_bricks`、`cracked_stone_bricks`、`chiseled_stone_bricks`、`cobblestone`、`mossy_cobblestone`、`andesite`、`polished_andesite`、`diorite`、`polished_diorite`、`granite`、`polished_granite`、`tuff`（及 polished/chiseled tuff）、`deepslate`、`cobbled_deepslate`、`deepslate_bricks`、`deepslate_tiles`、`polished_deepslate`、`blackstone`、`polished_blackstone`、`polished_blackstone_bricks`、`basalt`、`smooth_basalt`、`calcite`、`dripstone_block`、`sandstone`、`smooth_sandstone`、`cut_sandstone`、`chiseled_sandstone`、`red_sandstone`、`bricks`、`mud_bricks`、`packed_mud`、`prismarine`、`prismarine_bricks`、`dark_prismarine`。
- **混凝土/陶瓦/羊毛/地毯**：`<颜色>_concrete`、`<颜色>_terracotta`、`glazed_terracotta`、`<颜色>_wool`、`<颜色>_carpet`（颜色：white, orange, magenta, light_blue, yellow, lime, pink, gray, light_gray, cyan, purple, blue, brown, green, red, black）。还有 `terracotta`（未染色）、`white_terracotta` 等。
- **石材变体/木材**：`<木种>_planks`、`<木种>_log`、`<木种>_wood`、`stripped_<木种>_log`、`<木种>_leaves`（木种：oak, spruce, birch, jungle, acacia, dark_oak, mangrove, cherry, pale_oak 等按版本）。`bamboo_block`、`bamboo_planks`、`bamboo_mosaic`。
- **玻璃/透明**：`glass`、`tinted_glass`、`<颜色>_stained_glass`、`glass_pane`、`<颜色>_stained_glass_pane`、`ice`、`packed_ice`、`blue_ice`。
- **金属/贵重**：`gold_block`、`iron_block`、`copper_block`、`exposed_copper`、`weathered_copper`、`oxidized_copper`、`cut_copper`、`waxed_copper_block` 及各氧化阶段，`netherite_block`、`diamond_block`、`emerald_block`、`lapis_block`、`amethyst_block`、`raw_gold_block`。
- **下界/末地/幻想**：`quartz_block`、`smooth_quartz`、`chiseled_quartz_block`、`quartz_pillar`、`quartz_bricks`、`purpur_block`、`purpur_pillar`、`end_stone`、`end_stone_bricks`、`obsidian`、`crying_obsidian`、`nether_bricks`、`red_nether_bricks`、`shroomlight`、`glowstone`、`sea_lantern`、`froglight` 系列。
- **自然/地形**：`grass_block`、`dirt`、`coarse_dirt`、`rooted_dirt`、`podzol`、`mycelium`、`mud`、`clay`、`sand`、`gravel`、`moss_block`、`snow_block`、`powder_snow`、`sculk`、`soul_sand`、`soul_soil`、`magma_block`。

## 3. 形状方块（让立面有进深和线脚的关键）

以下“属性”写的是完整状态；`waterlogged` 默认 `false`，放在水里时改 `true`。

| 方块 | 示例状态 | 说明 |
|---|---|---|
| 楼梯 `<木种>_stairs` / `<材质>_stairs` | `oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]` | `facing`=朝上的高侧方向；`half=top` 可做倒挂/檐下；`shape=inner_left/inner_right/outer_left/outer_right/straight` 处理转角。**做坡屋顶、檐口线脚、窗楣、栏杆顶部** |
| 台阶 `<材质>_slab` | `stone_brick_slab[type=bottom,waterlogged=false]`（`top`/`double`） | 腰线、栏杆压顶、地台收边、半高窗台；`double` 等于整块 |
| 墙 `<材质>_wall` | `stone_brick_wall[up=true,north=low,east=none,south=none,west=none,waterlogged=false]` | 高度值 `none/low/tall`；做女儿墙、垛口、露台栏杆、回廊栏板 |
| 栅栏/栅栏门 | `spruce_fence[north=true,east=false,south=true,west=false,waterlogged=false]`、`spruce_fence_gate[facing=north,in_wall=false,open=false,powered=false]` | 栏杆、围栏、花园小门 |
| 玻璃板/铁栏杆 | `glass_pane[...]`、`iron_bars[...]` | 与栅栏同样的四向属性；做花窗格、阳台护栏、灯笼架 |
| 门 `<木种>_door` / `<金属>_door` | `spruce_door[facing=north,half=lower,hinge=left,open=false,powered=false]` | 门占两格：`half=lower` + `half=upper` 成对放置；朝向与铰链要一致 |
| 活板门 `trapdoor` / `<木种>_trapdoor` | `oak_trapdoor[facing=north,half=top,open=false,powered=false,waterlogged=false]` | 窗板、地窖门、吊顶灯槽、装饰格栅 |
| 地毯 | `<颜色>_carpet`（无属性） | 走廊红毯、室内分区、台阶铺毯 |
| 铁链 | `chain[axis=y,waterlogged=false]` | 吊灯、吊桥、缆索（`axis=x/y/z`） |
| 灯笼/灵魂灯笼 | `lantern[hanging=true,waterlogged=false]`、`soul_lantern[...]` | 街道、门廊、室内氛围灯；可挂在实体下方 |
| 蜡烛/烛台 | `candle[candles=1..4,lit=true,waterlogged=false]`、`candle_cake[lit=true]` | 桌面、祭坛、窗台细节 |
| 营火/火盆 | `campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]` / `soul_campfire[...]` | 庭院、营地、露天灶台（注意烟雾/支承） |
| 雪层 | `snow[layers=1..8]`（`layers=8` 接近整格）；`snow_block` 为完整块 | 屋顶积雪、园林地面层次 |
| 藤蔓/苔藓/植物 | `vine[up=...,north=...,...]`、`glow_lichen[...]`、`moss_carpet`、`short_grass`、`fern`、`pink_petals[flower_amount=1..4,facing=...]`、`dripleaf` 等 | 墙面绿化、废墟藤蔓、园林地被；以目标版本文档核对属性，不确定就用无属性默认状态 |
| 花/作物 | `poppy`、`oxeye_daisy`、`cornflower`、`lily_of_the_valley`、`pink_tulip`、`white_tulip`、`sunflower[half=lower/upper,facing=east]`、`lilac[...]`、`rose_bush[...]`、`peony[...]` | 花圃、花箱、室内瓶花；高的花占上下两格 |
| 竹子/甘蔗/仙人掌 | `bamboo[age=0,leaves=none,stage=0]`、`sugar_cane[age=0]`、`cactus[age=0]` | 园林与室内绿植（甘蔗/仙人掌要放在沙/土上） |
| 叶子/原木 | `oak_leaves[persistent=true,distance=1,waterlogged=false]`、`oak_log[axis=y,waterlogged=false]` | 树冠、花架、室内盆景；`axis=x/z` 做横梁与倒木 |
| 铁轨 | `rail[shape=north_south,waterlogged=false]`、`powered_rail[...]`、`detector_rail[...]`、`activator_rail[...]` | `shape`：`north_south`/`east_west`/`ascending_north` 等；做矿道、观光铁道 |
| 红石与机械 | `redstone_wire[power=0..15,north=...,...]`、`lever[face=floor,facing=north,powered=false]`、`button[...]`、`pressure_plate`、`piston[facing=...,extended=false]`、`observer[facing=...]`、`hopper[facing=down,enabled=true]`、`tripwire_hook[...]` | 机关、可交互装饰、自动化；非必须，按用户需求使用 |
| 家具类 | `bed[part=foot/head,facing=north,occupied=false]`（占两格）、`chest[facing=north,type=single,waterlogged=false]`、`barrel[facing=...,open=false]`、`bookshelf`、`chiseled_bookshelf[facing=...,slot_0_occupied=false,...]`、`crafting_table`、`furnace[facing=...,lit=false]` | 床与双层方块要成对放置；`type=left/right` 可做双箱 |
| 旗帜/告示牌 | `red_banner[rotation=0]`、`red_wall_banner[facing=north]`、`oak_sign[rotation=0,waterlogged=false]`、`oak_wall_sign[facing=north,waterlogged=false]` | 旗帜悬挂方向 0–15；告示牌文本需方块实体（本库不写 NBT 文本）；可做建筑铭牌 |
| 画/展示 | `item_frame[facing=...,map=false]`、`glow_item_frame[...]`、`armor_stand`、`flower_pot`、`decorated_pot` | 室内画廊、盔甲架、瓶花与陶器 |

> 方块的**形状变体**（如 `oak_stairs`）在 1.13+ 是独立方块 ID，不是属性（不要写 `oak_stairs[shape=...]` 之外的 variant 属性）；每种材质/颜色/木种是各自独立的 ID（`stone_brick_slab`、`dark_oak_planks`……）。

## 4. 流体方块

| 状态 | 说明 |
|---|---|
| `water[level=0]` | 静止水源（**默认推荐**）：水池、喷泉、护城河、倒影池、浴池 |
| `lava[level=0]` | 静止岩浆源：熔岩池、锻造炉、装饰火沟（同样必须围护） |
| `water[level=1..7]` / `lava[level=1..15]` | 流动状态，**勿用**：不会模拟流动，放入存档可能扩散/不一致 |
| `bubble_column[drag=false]` | 气泡柱（需在水中，可做水族馆/喷泉效果，谨慎使用） |
| `waterlogged=true` 的形状方块 | 含水方块（如 `oak_stairs[...,waterlogged=true]`）；由游戏处理水，不需要再单独放水格，`mcgen` 不会把它当作水格 |

**围护要求（D1）**：每个 `water`/`lava` 格的水平四邻与正下方必须是实体方块或同类流体；网格边界视为开放 → 直接算泄漏。用 `audit.fluid_containment_audit(g)` 检查，泄漏必须为 0。水池沿口可加台阶/墙/栏杆/灯具/花箱提升精美度，但别堵住通道。

**流体不是承重面**：`mcgen.audit.solid_mask` 把空气与流体都视为非实体；`B1/B3` 不会把水/熔岩当作支承。水面上的桥面、平台必须另有实体支撑（桥墩/拱券/底板）。

## 5. 审计与渲染注意点

- `mcgen.audit.solid_mask` 把**非空气、非流体**的方块都当作支承面（包括楼梯、台阶、栅栏、树叶、花等）——这是几何近似，不判断游戏内真实承重/连接规则。**承重结构请自觉用完整实体方块**，形状方块与植物用作装饰、线脚与非承重构件；必要时用 `extra_non_solid=[...]` 把装饰方块排除出支承判定，或在专项审计里按方块状态逐类核对。
- 通行（C3）默认以空气为可通行格（`flood_from_seeds(..., passable=air)`）；如果用了台阶、楼梯、活板门、栅栏门等可通行/可攀爬方块，需在项目审计里把它们合理计入可通行集合或明确保证主通道全为空气净空。
- 离线预览按**方块 base 名**近似配色，楼梯/台阶/栅栏等与其完整方块同色；`render.HEX` 已扩充常见方块颜色，未知方块渲染为品红 `#ff00ff`，用 `render.missing_colors(g.palette)` 查出并传 `colors={"my_block": "#RRGGBB"}` 补色。
- 流体在预览中渲染为近似色（水蓝、熔岩橙），不表现透明/流动。
