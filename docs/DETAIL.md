# 建筑生成模式

「建筑生成」是 DSH 的一个独立 Agent 预设（模式）。新建会话时选择它，就能得到专门用于 **用代码生成 Minecraft 建筑结构文件** 的助手：轻量参考历史风格记忆 → 开场问清你的设计意图 → （按需）网络调研、只提炼风格语汇 → 设计确认 → 全方块/流体语汇生成 → 独立格式校验 → 严格结构审计 → 离线预览与打磨迭代 → 交付审查闸门 → 交付。面向各种建筑类型与风格（宫殿、寺庙、城堡、现代楼、塔、桥、园林、幻想建筑等），不预设某一种建筑。

## 开场会先问你（ask_user_question）

进入任何新建筑任务时，助手第一次回复会先结构化提问，至少确认：

1. **目标 Minecraft 版本（每次必问，绝不省略、不默认沿用或从记忆推断）**：版本决定 DataVersion 与可用方块/状态；本包只验证过 26.3（DataVersion 5023），其他版本须查官方数据/存档 `level.dat` 核对，不能确认会先说明并与你确认。
2. 建筑类型 / 风格（给 4–6 个均衡多样的可选项，也可自定义；**不会因为历史记忆而偏向某一风格**）
3. 三轴尺寸：**X=东西宽、Y=高（y=0 为底）、Z=南北长**
4. 原创设计 还是 参考复刻（复刻需可信底稿）；想要某类参考时会先调研再做原创
5. 是否需要内饰与园林
6. 交付文件名（默认中文：`<建筑名>_<X>x<Y>x<Z>.litematic`）

拿到回答后先给出简短「设计确认单」（风格定位与参考来源、体量清单与支承、尺寸、内饰/园林、文件名），你确认后才开始写生成代码。

## 全方块与流体

不限制只用完整方块：

- **形状与功能方块**：楼梯、台阶、墙、栅栏、栅栏门、门、活板门、玻璃/玻璃板、铁栏杆、地毯、告示牌、旗帜、按钮、铁链、灯笼、蜡烛、营火、雪层、植被、花、竹子、铁轨、红石元件、床/箱子/书架/家具等，按目标版本写全属性。
- **任何能建筑的方块都可以用**：铁砧（`anvil`/`chipped_anvil`/`damaged_anvil`）、避雷针（`lightning_rod`）、末地烛（`end_rod`）、钟、酿造台、炼药锅、砂轮、切石机、锻造台、制图台、制箭台、织布机、堆肥桶、蜂箱、讲台、附魔台、重生锚、信标、导管、头颅/龙首、花盆、陶罐、物品展示框、盔甲架、家具、红石元件等都可按场景自由使用，不必自我设限。
- **流体方块**：静止水源 `water[level=0]`、静止熔岩 `lava[level=0]`，以及 `waterlogged=true` 的含水方块；水/熔岩必须围护（D1），且不得被当作承重面。
- 完整写法与注意事项见技能参考 `block-palette.md` 与 `design-guide.md` 第 6 节。

## 朝向绝不出错（楼梯/门/床等）

- 新增 `mcgen.shapes` 朝向安全助手：`stairs`、`stair_flight`、`slab`、`door`、`trapdoor`、`bed`、`tall_plant`、`axis_fill`、`pillar`。预设与技能要求朝向敏感方块（楼梯、门、活板门、床、两格高花、原木/柱/铁链等）**必须用助手生成，禁止手写 `facing/axis/half`**。
- 关键规则：bottom 楼梯的 `facing` = 全方块/高侧方向 = **上坡方向**（north=-Z 等）；直跑楼梯每升高 1 格沿 facing 方向前进 1 格。U 形回转、镜像双跑、对向台阶的每一跑有自己的上坡方向，必须分别设置，不能照抄同一 facing——这是“有的楼梯对、有的错”的根因。门自动成对放置并保持 facing/hinge/open 一致；床脚/头沿 facing 相邻；原木/柱 axis 与实际方向一致。
- 新增审计 `C5 朝向与配对一致性`（`audit.orientation_audit`，默认必备）：检查楼梯状态完整且 facing 与几何一致、门上下配对、床 foot/head、高花上下配对；`problems` 必须为 0，故意装饰朝向须用 `allow` 显式豁免。

## 场地饱满：在用户设想的结构之内尽量做建筑（绝不改结构）

- **用户设想第一**：用户明确提出的整体结构、轮廓、形状、分区、布局、尺寸、轴向与风格是硬约束，优先级高于饱满度、覆盖率、精美度与去方盒化。例如用户要「环形、中间一个大岛、外面一层层圆环」，成品必须保持圆环结构，只能在圆环上/环带内找地方布置建筑与景观，不得改成方形、取消/合并环带或改变层次轮廓；认为结构需要调整时必须先向用户说明并取得确认。设计确认单必须复述这些硬约束，生成前/交付前逐条核对。
- 在这个前提下，预设人格、技能与设计指南要求把可建区域尽量用起来：主体之外补建配楼/翼楼/塔楼/门楼/连廊/院墙/仓房/工坊/民居/码头/亭台，以及庭院、广场、露台、台阶、花坛、树阵、水景、灯柱、雕塑、摊位等景观，形成完整建筑群/小镇/庄园/寺庙群，不要空旷孤立的建筑；环形方案沿环带分段布置建筑组团与景观。
- 新增审计 `E7 场地饱满度（不改用户设想）`（`audit.coverage_audit`，默认必备）：记录地面层非空气覆盖率（参考目标 ≥90%）、地上列覆盖率（参考目标 ≥65%，推荐 ≥75%）与空白列数，并写明用户设想的结构约束是否保持；不达标时先在不改结构的前提下增加体量与景观后全链重跑；若结构本身受限，以用户设想为准并在 detail 说明“受用户结构设想约束，覆盖率 X%”，禁止为凑数字改结构；水域/广场等有意留空须说明用途并配池岸、灯柱、花坛、码头、雕塑等细节。

## 网络调研与原创边界

- 当你想要具体风格、建筑类型、年代/地区或提到参考对象时，助手会先用 `web_search` / `web_fetch` 搜集多个来源，提炼轮廓、材质、装饰母题与室内/园林语汇。
- **只学设计规律与氛围，不照搬、不逐块复刻任何现成作品、投影或教程**；交付时列出参考来源并注明原创设计。只有你提供了可信底稿才按其复刻。
- 调研可跳过（没有网络、你不要求，或直接用内置 `style-catalog.md`），交付中会如实说明。

## 追求极致精美

“通过审计”只是最低线。模板/技能要求至少完成一整轮打磨：生成并查看预览 → 找出最粗糙的 3–5 处 → 改进轮廓与天际线、体量主次与收分、立面进深（檐口/窗框/壁柱/腰线）、材质配色、装饰母题、灯光氛围、室内陈设、园林景观 → 重跑全链。审计中新增 `E5 精美度打磨`（记录打磨前后改了什么、使用了哪些形状方块/灯具/植被/流体）与 `E6 原创声明与参考来源`，两者都是交付闸门的默认必备项。

## 去方盒化与曲线造型

- 拒绝“方盒 + 三角顶”的克隆建筑：平面要有翼楼、门廊、角楼、凸窗、切角或圆形体量；屋顶至少混合 2 种形式（弧线坡顶、圆锥顶、穹顶、洋葱顶/钟形顶、重檐、多山墙、老虎窗、尖塔、平屋顶露台）；立面要有勒脚、壁柱/扶壁/半木构架、腰线、檐口、窗楣窗台、拱窗/玫瑰窗/圆窗、门廊台阶、阳台栏杆与灯笼/铁砧/避雷针/末地烛/钟等装饰；**禁止整面墙等距复制同款方窗、禁止相邻建筑复制粘贴、禁止大面积高对比 1×1/2×2 棋盘格铺地**（广场改用低对比混色、环形/放射/带状镶边/中央徽章/花坛等设计）。每个主要建筑至少 2–3 个非方盒特征，E5 检查需写明去方盒化措施。
- 新增 `mcgen.curves` 曲线造型助手：`cylinder`（圆塔/圆筒，可空心放螺旋梯）、`cone_roof`（圆锥/多边攒尖顶）、`dome`（半球/椭球穹顶）、`layered_dome`（自定义半径序列做洋葱顶/钟形顶，向上变宽需 `check_monotonic=False` 并补支承）、`arch_offsets`（圆拱/尖拱/平拱窗门掩码）、`disc_offsets`（圆盘/环带/圆形花坛/环形铺装）；圆环屋檐楼梯用 `shapes.stairs_toward_point` 指向圆心。相关规则见 `design-guide.md` 第 13 节与 `style-catalog.md`（法国文艺复兴城堡、都铎半木构等）。

## 艺术发挥与场地融合

- **鼓励大胆发挥艺术细胞**：在用户结构硬约束内，可以把环带/场地做成有主题叙事的完整艺术场景，而不是方盒排排坐。环形/弧形场地的建筑与回廊要顺应弧线——用 `curves.annulus_offsets` / `curves.arc_offsets` / `curves.disc_offsets` 做弧形/扇形/环形平面、弧形回廊、扇形阶梯剧场、环形台地/花坛/水池/观景廊，沿切线或放射方向布置；高差用梯田台地、挡土墙、台阶、坡道、拱桥、露台衔接；建筑底部用勒脚/基座/铺装/花坛/绿化与地形融合，**禁止孤立的方盒平台+方盒房子直接摆在草地/草坪上**。鼓励地标焦点（主塔、穹顶大殿、钟楼、喷泉、观景台）、非对称有机构图、多样屋顶与材质色彩节奏、主题分区（集市/神殿/学院/花园/码头/工坊/观星台等）。规则见 `design-guide.md` 第 13、14 节；E5 必须写明艺术与场地融合做法并确认没有孤立方盒平台。

## 建筑合理性与审美提升（跨模型通用）

- **真楼梯 vs 假楼梯**：新增 `C7 楼梯真实性` 审计（`audit.stair_audit`）与 `shapes.staircase` 助手——室内/通行楼梯必须是真楼梯方块（bottom `*_stairs`）：主/公共楼梯净宽 ≥3（服务梯 ≥2，禁止 1 格），每级下方有阶梯状梯梁、上方 ≥2 格可通行净空（上层楼板开楼梯井）、顶层同层平台、底层可站立地面；**检测并禁止用完整方块堆出的实心阶梯状楔形/假楼梯**（`solid_wedge_stair`），仅室外纪念台地/看台/屋顶装饰可用 `allow_solid_wedges` 显式登记。`shapes.staircase` 自动生成真楼梯、梯梁、平台并清出净空。
- **门与入口比例/对齐/显眼度**：新增 `C8 入口比例、对齐、连续性与显眼度` 审计（`audit.entrance_audit`）与 `shapes.grand_entrance`（居中拱门+同宽大门/铁栅门/敞开拱门+可选门框）、`shapes.archway`、`shapes.double_door`——大拱门/大开口/大拱窗（含玻璃彩窗填充）不能只塞小门（`small_door_in_large_opening`）；门中心必须与拱门/开口/拱窗中心对齐（偏移 >0.75 格报 `door_misaligned_with_opening`）；入口净宽与走廊匹配、禁止宽走廊窄入口（`narrow_entrance`）；主入口居中显眼，角落入口允许但必须有灯/旗帜/招牌/门廊等标识（`hidden_entrance_unmarked`）；门 2 高成对且有地板；门的美观按“怎么好看怎么来”，宽门/高门/铁栅门/门廊皆可。
- **悬空装饰/游离构件**：新增 `B5 悬空/游离装饰与连通性` 审计（`audit.attachment_audit`）——按 6 邻域连通分量检查所有非空气方块：桌面/半空漂浮的方块、地毯、蜡烛、家具等未接地小分量报 `floating_component`；用户同意的浮空岛/浮空平台等大连通块需用 `allow_floating_boxes` 或 `allow_ungrounded_large=True` 显式声明；桌面摆件必须落在桌面上，吊灯用灯笼或链条连到天花板，壁挂物贴墙。
- **玩家尺度可达**：新增 `C6 玩家尺度可达性`（`audit.walkability_audit`），按 Minecraft 玩家 1×1.8 建模（支撑上方 2 格净空；0.5 台阶可上、可跳 1 格、可下 3 格；门视为可开启；栅栏/墙/玻璃板阻挡），验证从室外入口经门、室内、真楼梯到各层主要房间全部可达（`unreached=0`）。
- **审美量化**：新增 `E8 审美评分表`（`audit.aesthetic_rubric`），10 维（轮廓/体量/立面进深/屋顶艺术/材质配色/窗与母题/室内陈设/场地融合/通行合理性/原创细节）各打 1–5 分并写具体证据，单项 ≥3、均分 ≥4.0；闸门新增 G7 独立核对分数与证据。预设与技能要求两轮迭代：先修合理性（C6/C7/C8）再挑 E8 最低 2 项提升。
- **透视预览**：新增 `render.render_perspective`（体素光线步进，近似配色），生成入口/楼梯/大厅的玩家视角图，用 `read_image` 亲自查看楼梯是否真台阶、净空、门/拱比例、入口显眼度、走廊连续性与室内空旷感。详见 `references/architecture-rationality.md`。
- **E9 确定性去方盒化审计（v3，含核心体量与长平墙）**：`audit.building_audit(g, buildings)`——项目登记每栋主建筑 bbox（紧贴建筑自身，y0 为建筑地基/地板层，不含地形/广场；必要时 `footprint_y`），footprint 取 bbox 内非空气柱**最大 4-连通分量**（排除周边树/路灯）并填洞。逐栋检查：①`boxy_footprint`（`(rect_ratio≥0.90 且 corners≥3)` 或 `rect_ratio≥0.97` → 纯矩形方盒）；②`boxy_core`（形态学开运算 r=min(12,max(3,round(0.18×外接矩形短边))) 剥离角塔/凸窗/小门廊后，核心 footprint 仍满足 `(core_rect_ratio≥0.95 且 core_corners≥3)` 或 `core_rect_ratio≥0.985` → **长方体主体+四角圆塔/凸窗不算去方盒化**，主体核心本身必须改成 L/U/T/十字/八角/切角/圆弧或带真实翼楼/半圆后殿）；③`flat_facade`（20%–80% 高度带内四面墙中段 60% 外缘坐标变化 <2 格）；④`flat_wall`（每面墙最长连续同一外缘坐标 ≥40 格 `flat_wall_run` → 超长平直大墙面，正常 L/U 翼墙 18–26 格不误伤；必须沿墙每隔 4–6 格做 2–3 格进深的壁柱/扶壁/凸窗/门廊/阳台/窗框/退台打破）；⑤`repetitive_building_shape`（两栋归一化 footprint IoU≥0.90 克隆模板）。阈值：main_buildings≥1、boxy/flat（含 flat_wall）/repetitive 全为 0。E8 必须传入 `building_report=geo` 做客观交叉核对（objective 不通过或自评与客观矛盾则 E8 FAIL）。闸门 G7 校验 E8 分数/证据/objective，G8 校验 E9 数据。
- **E10 建筑密度与数量审计（在允许范围内尽量做建筑）**：新增 `audit.building_density_audit(g, buildings, allowed_mask=None)`——可建陆地默认取所有有非空气方块的列（浮岛/山地按实际占用列，不依赖单一 ground_y；可用 `allowed_mask` (X,Z) 布尔掩码限定用户允许的可建区域，如只允许圆环带）。建筑 footprint 并集 / 可建陆地面积 `built_ratio` 目标 **≥0.30（推荐 ≥0.40）**；主建筑数量 `building_count ≥ min_buildings`（陆地 <4000 格最少 1 栋，否则 `max(3, round(land_area/12000))`）。不达标报 `buildings_too_sparse` / `too_few_buildings`：在用户设想允许范围内继续增加配楼/殿堂/学院/工坊/仓房/民居/塔楼/亭阁/天文台/商店/码头仓等真实建筑（每栋通过 E9），不要只用草坪/广场/树林占满土地；不得修改用户结构设想。闸门 G9 校验 E10（ok、problems=0、built_ratio≥target、building_count≥min_buildings、land/built area>0）。
- **非矩形建筑助手**：`curves.l_shape_offsets / u_shape_offsets / t_shape_offsets / cross_offsets / octagon_offsets / rect_offsets`；`shapes.footprint_floor / footprint_walls`（按平面生成地板/墙）、`gable_roof / hip_roof`（双坡/四坡屋顶）、`bay_window`（凸窗）、`stepped_terrace`（退台）；配合已有 `curves.cylinder/cone_roof/dome/layered_dome`。
- **门完全可选**：`shapes.grand_entrance` 的 `gate="auto"` 对宽门（width>2）默认 **open（敞开拱门/门廊，不放门）**，窄门(width≤2)默认双开门；也可显式 `"doors"`（建议宽 2–4）/`"bars"`（铁栅/闸门）/`"open"`。C8 新增 `door_row_overuse`：同一门洞并排 ≥5 扇单格门像栅栏/柜门，判不合格；C8 不要求必须有门，门由 AI 按用途与风格判断“怎么好看怎么来”。
- **闸门默认必备编号更新为**：`A1 B1 B3 B5 C5 C6 C7 C8 E5 E6 E7 E8 E9 E10`（有室内加 `C3`，有水/熔岩加 `D1`）；G1–G9（G7 校验 E8 与 objective，G8 校验 E9，G9 校验 E10）。

## 大型结构分区（多个投影文件）

- 当结构任一边 > 512 格、非空气方块超过约 150 万、用户要求分块或加载/渲染卡顿时，主文件通过审计与闸门后运行 `scripts/split_litematic.py`（或 `mcgen.split.split_litematic`）按默认 `256×256×256`（可调 `--tile-size`，支持 N 或 X,Y,Z）切成多个独立可校验的 `.litematic`，输出到 `out/分区/`。
- 每个分区文件名自带分区序号、X/Y/Z 网格编号与原结构坐标范围，例如 `天空之城_分区01_X1_Y1-Z1_x0-255_y0-195_z0-255.litematic`；同时生成 `分区清单.json`（每块 file/bounds/offset/size/non_air/sha256/format_ok）与 `分区说明.md`（分区表、俯视位置示意图、放置方法）。默认每块裁剪至自身非空气包围盒，`--no-trim` 保留完整网格尺寸，`--keep-empty` 保留空块；脚本逐块校验格式并核对非空气方块总数与源文件一致。
- **必须保留不分区完整版**：脚本只读取源文件，绝不删除、移动或改写它；完整未分区的 `<建筑名>_<X>x<Y>x<Z>.litematic` 原样留在 `out/`（sha256 不变），分区放在 `out/分区/`。`分区清单.json` 的 `full_file` 与 `分区说明.md` 首行都标明完整版路径与 sha256。交付时**必须同时**给出完整版（整体查看、留档、整体审计、一次摆放）与分区目录（游戏内分块摆放），不得只交分区或用分区替换完整版。
- 所有 `offset` 相对原结构原点 `(0,0,0)`；在 Minecraft + Litematica 中按每块 offset 放置即可无缝拼回完整结构。正文先写完整未分区版文件名，再逐块说明编号/文件名/范围/放置偏移与总块数。

## 网络调研失败时的降级

- 网页工具失败很常见：搜索可能超时或返回 0 结果（如 `ddg-lite timed out after 10s`、`engine "bing" returned 0 results`）；抓取可能被 SSRF 防护拦截（本机 DNS/代理把域名解析到内网/保留地址，如 `en.wikipedia.org resolves to private address 2001::1`）、被 Cloudflare 反爬拒绝（`HTTP 403, cf-mitigated: challenge`，如 britannica.com）或超时。`minecraft.wiki` 等页面通常可直接取回。
- 技能规定：失败时换短关键词/可访问域名（minecraft.wiki、zh.minecraft.wiki、官方文档等）最多重试 1–2 次；仍失败或用户不需要调研则停止调用网页工具，改用内置 `style-catalog.md` 与通用建筑知识继续原创，E6/交付说明如实写“调研受限/未做网络调研，基于内置风格目录原创”；只引用实际取回或确有摘要的来源，不编造。

## 轻量风格记忆

- 提供 `scripts/style_memory.py`：`list` 查看、`remember` 追加、`forget` 删除、`path` 显示路径；默认存 `~/.dsh/mc-builder/style-memory.json`（沙箱不可写时回退到工作区 `.dsh/mc-builder/style-memory.json`，也可用 `MC_STYLE_MEMORY` 指定），最多保留最近 24 条简短记录（风格名/类型/几个关键词/配色/一句话备注/时间）。
- **记忆只作背景参考，用来保持多样性与避免重复，不是默认推荐**：每次开场仍给出均衡覆盖多种风格的选项，不会一推荐就是用户上次提过的风格，也不会把旧风格设为默认；只有你明确说“按以前的偏好/老样子”时才重点参考。你要求不记或删除时会用 `forget` 处理。

## 严格审查

交付前必须全部通过，任何一项失败都要修复并重跑整条链，禁止带问题交付：

1. **独立格式校验**（`validate_litematic.py`）：重新解析磁盘字节流，核对 DataVersion、Litematica v7.1、尺寸、调色板、位流与方块计数。
2. **结构审计**（`mcgen.audit`，项目 `审计报告.json`）：必带编号 `A1` 格式、`B1` 基础落地（悬空列=0）、`B3` 屋顶/主要水平体量支承（缺口=0）、`B5` 悬空/游离装饰与连通性（`attachment_audit` problems=0）、`C5` 朝向与配对一致性（`orientation_audit` problems=0）、`C6` 玩家尺度可达性（`walkability_audit` unreached=0）、`C7` 楼梯真实性（`stair_audit` problems=0，禁止实心假楼梯）、`C8` 入口比例/连续性/显眼度（`entrance_audit` problems=0）、`E5` 精美度打磨、`E6` 原创声明与参考来源、`E7` 场地饱满度（`coverage_audit`）、`E8` 审美评分表（`aesthetic_rubric`，10 维 1–5 分 + 证据，单项 ≥3 均分 ≥4.0）；有室内必须 `C3` 可达；有门 `C1` 贯通、有楼梯 `C2` 净空；有水/熔岩 `D1` 泄漏=0（`fluid_containment_audit`）；预览 `E3`。每项都要有量化证据。
3. **预览自查**：生成并亲自查看 `预览/` 下的中文命名 PNG（立面/剖面/俯视 + 至少 3 张 `render.render_perspective` 玩家视角透视：入口/楼梯/大厅或走廊；近似配色，不是游戏截图）；未知方块渲染为品红时需补色；重点看楼梯是否真台阶可走、净空、门/拱比例、入口显眼度与走廊连续性。
4. **交付审查闸门**（`review_gate.py`）：自动核对格式、审计全部通过、审计 `sha256` 等于最终文件、必备编号已 PASS（默认 `A1/B1/B3/B5/C5/C6/C7/C8/E5/E6/E7/E8/E9/E10`，有室内加 `C3`，有水/熔岩加 `D1`）、G7 核对 E8 评分表（十维齐全、各 1–5 分、证据非空、单项 ≥3、均分 ≥4.0）与 objective 交叉核对；G8 核对 E9（ok、problems=0、main_buildings≥1、boxy/flat/repetitive=0、buildings 非空）；G9 核对 E10 建筑占地率与主建筑数量、预览存在；输出 `交付审查报告.json` 且 PASS 才允许交付。

## 内置技能 `mc-structure-builder`

- `references/style-catalog.md`：多建筑类型/风格的设计要素、体量策略、支承风险与材质配色。
- `references/block-palette.md`：全方块与流体语汇（方块状态语法、形状方块/家具/植被/灯具/红石/流体示例与审计注意点）。
- `references/design-guide.md`：通用设计方法（体量、支承、比例、全方块运用、流体、精美度标准、场地饱满、朝向安全、风格记忆原则、去方盒化与曲线造型、艺术发挥与场地融合、建筑合理性与审美提升、预览自查）。
- `references/architecture-rationality.md`：建筑合理性与审美提升——真楼梯/假楼梯、门与拱门比例、入口显眼度、玩家尺度通行、10 维审美评分表、透视预览、反例→正例对照。
- `references/case-potala.md`：从真实布达拉宫风格山城会话（4 轮迭代、最终 R2 版审计 63/63）提炼的案例与事故数据。
- `references/litematic-format.md`：`.litematic` v7.1 的 NBT 字段、位打包、调色板与版本规则。
- `references/quality-checklist.md`：严格验收清单、检查编号与交付闸门要求。
- `references/mcgen-api.md`：工具库 API（含流体围护、base 计数、扩充配色、风格记忆）。
- `scripts/mcgen/`：体素网格、`.litematic` 写出/读取/独立校验、离线渲染、结构审计原语（含悬空/连通性 B5、朝向 C5、玩家尺度可达 C6、楼梯真实性 C7、入口比例/对齐 C8、体量造型/核心方盒/长平墙 E9、建筑密度与数量 E10、覆盖率 E7、审美评分表 E8 与 objective 交叉核对、语汇统计 design_metrics）、朝向/建筑助手 `shapes`（含 staircase/archway/double_door/grand_entrance/footprint_floor/footprint_walls/gable_roof/hip_roof/bay_window/stepped_terrace）、曲线造型助手 `curves`、分区助手 `split`、透视渲染 `render_perspective`。
- `scripts/style_memory.py`、`scripts/split_litematic.py`、`scripts/review_gate.py`、`scripts/validate_litematic.py`、`scripts/example_house.py`、`scripts/scaffold.py`。

## 中文命名

结构文件默认 `<建筑名>_<X>x<Y>x<Z>.litematic`（如 `雪山城堡_200x120x300.litematic`）；预览放 `预览/`（`正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`）；报告为 `格式校验报告.json`、`审计报告.json`、`交付审查报告.json`。

## 怎么用

1. 新建会话，在模式/预设选择器中选择 **建筑生成**。
2. 描述目标（想建什么、大概风格、想要参考的方向；尺寸可等它问）。
3. 回答开场提问、确认设计确认单。
4. 等待交付：结构文件、审计报告、预览图、精美度打磨记录与参考来源；在 Minecraft + Litematica 中加载实测由你完成。

## 已知限制

- 仅验证过 **Minecraft 26.3（DataVersion 5023）+ Litematica 0.29.3（格式 v7.1）**；其他版本需核对 DataVersion 与方块状态（开场会每次都问你版本）。离线校验只检查语法与结构，**不能判断方块 ID/属性是否存在于目标版本**。
- 生成、校验与审计都在离线完成，**不等于游戏内加载实测**；离线预览不是游戏截图，流体与透明方块只是近似配色。
- 仅输出 `.litematic`；`.schem` / `.nbt` 需要另行扩展编码器。
- 技能自带的 `example_house.py` 可一键跑通「生成 → 格式校验 → 审计 → 预览 → 审查闸门」，输出 `DEMO OK` 且 `REVIEW GATE PASS`。
