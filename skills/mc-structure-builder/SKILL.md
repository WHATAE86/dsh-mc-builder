---
name: mc-structure-builder
description: 用代码生成 Minecraft 结构/投影文件（.litematic，Litematica）的通用方法与工具库，适用于任何建筑类型：开场需求访谈（**每次必问目标 Minecraft 版本**、建筑类型/风格、X-Y-Z 三轴尺寸、原创或复刻、内饰、文件名）、全方块与流体语汇、朝向安全的 shapes 助手（楼梯/门/活板门/床/高花/柱轴/真楼梯 staircase/拱门 archway/双开门）、曲线造型 curves 助手（圆塔/锥顶/穹顶/拱窗/环带弧段）与去方盒化设计规范、建筑合理性与审美提升（玩家尺度可达 C6、楼梯真实性 C7、入口比例/对齐/显眼度 C8 且门可选、10 维审美评分 E8 与客观交叉核对、确定性体量造型与重复度审计 E9）、透视预览、场地饱满度、网络调研参考再原创（含网页失败降级）、极致精美打磨、体量与风格设计、mcgen 生成与独立格式校验、强制结构审计、离线预览、中文命名与交付审查闸门。当用户要求用代码建造或生成 Minecraft 建筑、投影、蓝图、结构文件，或说“设计/生成一个建筑”时使用。
---

# Minecraft 结构生成（mc-structure-builder）

适用所有建筑类型：宫殿、寺庙、城堡、现代楼、塔、桥、园林、幻想建筑等。**不预设任何风格**——风格、尺寸、内饰由用户在开场访谈中决定，再从 `references/style-catalog.md` 取对应风格的设计要点；用户有具体参考对象时先网上调研，再原创设计。

## 硬性约束（先读）

**最高原则：用户设想第一。** 用户明确提出的整体结构、轮廓、形状、分区、布局、尺寸、轴向、风格定位是硬约束，优先级高于饱满度、覆盖率、精美度、去方盒化与任何“优化”。例如用户要「环形、中间一个大岛、外面一层层圆环」，成品必须保持这个圆环结构，只能在圆环上/环带内找地方做建筑与景观，**不得改成方形、不得取消或合并环带、不得改变层次与轮廓**。认为结构需要调整时先向用户说明并征得确认；设计确认单必须逐条复述这些硬约束，生成后核对代码确实遵守。

1. **先问再做。** 任何新建筑任务的第一步是调用 `ask_user_question` 工具做设计访谈（见下方“0. 开场设计访谈”），不得先写代码再问。用户只给了一部分信息时，问清缺项。
2. **每次必问版本。** 开场访谈必须逐项询问 **目标 Minecraft 版本（每次都要问，不得省略、不得默认沿用或从记忆/上次会话推断）**，以及风格、X/Y/Z 尺寸、原创/复刻、内饰与园林、文件名。版本决定 DataVersion 与可用方块/状态；本包只验证过 26.3（DataVersion 5023），其他版本须查目标版本官方数据或 `level.dat` 核对，不能确认就如实说明并先与用户确认。
3. **不冒充写实复刻、不照搬。** 没有可信底稿（现成投影/三维模型/测绘平立剖图）只能原创，并明确标注原创。网络调研只用于提炼设计语汇与氛围，**不得逐块复刻或照搬任何现成作品/投影/教程**。尺寸本身不是底稿。
4. **方块语汇不设限。** 不要默认只用完整方块，**任何能建筑的方块都可以用**（详列见 `references/block-palette.md`）：完整方块、楼梯、台阶、墙、栅栏、栅栏门、门、活板门、玻璃/玻璃板、地毯、告示牌、横幅、按钮、铁栏杆、铁链、灯笼、蜡烛、营火、灵魂火把、海晶灯/萤石/蛙明灯/末地烛、**铁砧、避雷针、钟**、酿造台、炼药锅、砂轮、切石机、锻造台、制图台、制箭台、织布机、堆肥桶、蜂箱、讲台、附魔台、重生锚、信标、导管、头颅/龙首、花盆、陶罐、物品展示框、盔甲架、植被花草、红石元件、家具等；水、熔岩、气泡柱等**流体方块**同样可用（静止源 `water[level=0]` / `lava[level=0]`，须围护；`waterlogged` 方块按版本写全属性）。按目标版本写全准确状态。
5. **朝向与配对绝不出错。** 楼梯、门、活板门、床、两格高花、原木/柱/铁链（axis）等朝向敏感方块**必须使用 `mcgen.shapes` 助手生成**，禁止手写 `facing/axis/half`；规则详见“3. 朝向安全”一节。交付前必须跑 `audit.orientation_audit(g)`，`problems` 必须为 0。
6. **不允许悬空装饰与游离构件（B5）。** 任何非空气方块都必须与地面/主体连通：桌面摆件落在桌面、吊灯用灯笼或 `chain` 连到天花板、壁挂物贴墙、地毯铺在楼板上；禁止“凭空漂浮的方块/地毯/蜡烛/家具”凑装饰。交付前 `audit.attachment_audit(g)` 的 `problems` 必须为 0；用户明确同意的浮空岛/浮空平台用 `allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...]` 或 `allow_ungrounded_large=True` 显式声明并在 detail 说明。
7. **楼梯必须是真楼梯，不能是实心阶梯墙。** 室内/通行楼梯必须用 `shapes.staircase`（或 `shapes.stair_flight` + 自己补平台/梯梁）生成真正的 bottom-half 楼梯方块：主楼梯/公共楼梯净宽 ≥3 格（服务梯/塔内 ≥2 格，禁止 1 格宽），每级下方有支撑（阶梯状梯梁，不要填成实心三角墙），每级上方至少 2 格可通行净空（上层楼板必须开楼梯井），顶层有同层平台、底层有可站立地面，且玩家能从入口一路走上去。**严禁**用完整方块逐列加高堆成“楼梯剪影”的实心楔形/假楼梯（这是 AI 最常犯的违和错误）；实心阶梯只允许用于室外纪念台地/看台/屋顶装饰等非通行造型，且必须在 C7 用 `allow_solid_wedges` 显式登记并说明。交付前 `audit.stair_audit(g)` 的 `problems` 必须为 0。
8. **门与入口比例协调、居中对齐、显眼、连续；门是可选的、要好看大气。** 大门/大拱门/大拱窗（含玻璃彩窗填充）不能只塞两扇小门：开口宽 ≥ 门宽+2 或门比开口窄却明显更矮时，应改比例协调的设计——宽大拱门/门廊优先做**敞开的拱门通道**（`shapes.grand_entrance(..., gate="open")`，也是宽门 `gate="auto"` 的默认）、铁栅/闸门（`gate="bars"`）或自定义宽大双开大门；窄门洞才放双开门/同宽门（宽 2–3）。**门不是必须的**，由你根据建筑用途与风格判断要不要门、放什么门；**不要在同一门洞并排 ≥5 扇单格门**（像栅栏/柜门，C8 `door_row_overuse`）。门必须与所在拱门/开口/立面中轴居中对齐（偏差 ≤0.75 格，用 `shapes.grand_entrance(center=...)` 或先算中心再放门）；入口净宽与走廊匹配（门/入口 ≥ 走廊宽-1，主走廊 ≥3 宽）；主入口放主立面中轴/主路尽头、门前有 ≥3 格直视空间与台阶/灯/门廊；角落入口允许但必须有灯/旗帜/招牌/台阶/门廊等标识。交付前 `audit.entrance_audit(g)` 的 `problems` 必须为 0。
9. **主建筑不能是长方体方盒、不能有长段平墙、也不能克隆模板（确定性审计 E9 v3）。** 交付前必须调用 `audit.building_audit(g, buildings)` 登记每栋主要建筑并跑硬指标（footprint 自动取 bbox 内非空气柱的**最大 4-连通分量**并填洞，排除混入的树/路灯干扰）：每栋主建筑 `boxy_footprint`（近似纯矩形 footprint）、`boxy_core`（形态学开运算剥离角塔/凸窗/小门廊后核心 footprint 仍近似纯矩形——**长方形主体+四角圆塔/凸窗不算去方盒化**）、`flat_facade`（20%–80% 高度带内四面墙中段 60% 外缘变化 <2 格）、`flat_wall`（每面墙最长连续同一外缘坐标 ≥40 格（`flat_wall_run`）——超长平直大墙面即方盒感（正常 L/U 翼墙不误伤），必须沿墙每隔 4–6 格做 2–3 格进深的壁柱/扶壁/凸窗/门廊/阳台/窗框/退台打破）、建筑之间 `repetitive_building_shape`（归一化 footprint IoU≥0.90 的克隆模板）必须全部为 0；`main_buildings ≥ 1`。bbox 紧贴该建筑自身（`y0` 取建筑自己的地基/地板层，不含周围地形/广场/草坪，必要时用 `footprint_y`）。主体核心必须改成 L/U/T/十字/八角/切角/圆弧平面或带真实翼楼/半圆后殿，用 `mcgen.curves` 的 `l_shape_offsets/u_shape_offsets/t_shape_offsets/cross_offsets/octagon_offsets` + `shapes.footprint_floor/footprint_walls`，屋顶随之变化（`shapes.gable_roof/hip_roof`、`curves.cylinder/cone_roof/dome/layered_dome`），再用 `shapes.bay_window/stepped_terrace`、角塔、门廊加层次；不能只在方盒四角加圆塔/凸窗就当过关。每栋主建筑要有不同形态，不允许白墙长方体+条纹坡顶换色复制。E9 的 `building_report` 必须传给 `aesthetic_rubric(..., building_report=geo)` 做 E8 客观交叉核对。
10. **玩家尺度通行可达（C6）。** 玩家 1×1.8：站立需要支撑上方 2 格可通行，门洞至少 2 高、主走廊净高 ≥3 净宽 ≥3（推荐 4）；家具不堵门/楼梯口/走廊；楼层之间必须有真实楼梯或梯子。交付前用 `audit.walkability_audit(g, seeds=[室外主入口脚部坐标], targets=[各层/各主要房间脚部坐标])` 验证 `unreached=0`。
11. **场地饱满、在允许范围内尽量做建筑（E10 硬审计）——但只在用户设想的结构之内。** 不允许空旷孤立的几栋大房子配大片草坪/广场/树林：**必须在用户设想允许范围内尽量做建筑**——增加配楼、殿堂、学院、工坊、仓房、民居、塔楼、门楼、亭阁、天文台、图书馆、商店、码头仓等真实建筑体量（每栋形态不同并通过 E9），形成完整聚落/城镇。交付前必须跑 `audit.building_density_audit(g, buildings, allowed_mask=...)`：可建陆地默认取所有有非空气方块的列（浮岛/山地按实际占用列，也可用 `allowed_mask` (X,Z) 布尔掩码限定用户允许的可建区域，例如只允许圆环带），建筑 footprint 并集 / 可建陆地面积 `built_ratio` 目标 **≥0.30（推荐 ≥0.40）**，主建筑数量 `building_count ≥ min_buildings`（陆地 <4000 格时最少 1 栋，否则 `max(3, round(land_area/12000))`）；报 `buildings_too_sparse` / `too_few_buildings` 就在允许范围内继续补真实建筑体量（不要只用草坪/广场/树凑数），problems 必须为 0，写入 E10 检查。`audit.coverage_audit` 仍记录地面/地上列覆盖率作为参考，但**用户结构硬约束始终优先**：任何建筑增加都只能在用户设想的结构（如圆环）内进行，禁止为了凑占地率/覆盖率修改用户要求的结构。
12. **追求极致精美、去方盒化、艺术发挥与场地融合。** “可交付”只是最低线。**拒绝“方盒 + 金字塔顶”**：平面要有翼楼/门廊/角楼/凸窗/切角或圆形/弧形体量，屋顶要有曲线、层叠、穹顶/圆锥/多山墙/老虎窗等变化，立面要有进深线脚与窗饰（不得整面墙复制粘贴同款方窗），地面**禁止大面积高对比棋盘格铺装**，相邻建筑**禁止克隆**；至少 2–3 个非方盒特征。用 `mcgen.curves`（`cylinder`/`cone_roof`/`dome`/`layered_dome`/`arch_offsets`/`disc_offsets`/`annulus_offsets`/`arc_offsets`）与 `mcgen.shapes` 做出圆塔、穹顶、弧顶、拱窗、弧形/环形建筑与台地。**建筑必须与地形/场地融合，且鼓励大胆艺术创作**：在用户结构硬约束内，不要千篇一律把方形小屋放在草坪上；环带上的建筑应顺应弧线（用 `arc_offsets`/`annulus_offsets` 做弧形平面、弧形回廊、扇形平台、环形花坛，沿切线/放射方向布置），高差用台阶、坡道、挡土墙、梯田台地、拱桥、露台连接，建筑底部用勒脚/基座/铺装/花坛/绿化与地面衔接（禁止孤立方形平台直接摆在草地上）；鼓励地标焦点、非对称构图、多样屋顶与色彩节奏、功能分区与叙事（集市/神殿/学院/花园/码头/工坊/观星台等），详见 `design-guide.md` 第 13、14 节。生成后亲自看预览并至少完成一整轮“看图—找问题—改进—重跑”的打磨。**审美用 10 维评分表（E8）量化**：每项 1–5 分并写具体证据，单项 ≥3、均分 ≥4.0，采用“第一轮合理性（C6/C7/C8）→ 第二轮审美（挑最低 2 项改进）”两轮迭代法，详见 `references/architecture-rationality.md`。
13. **严格审查、逐项证据。** 交付前必须全部通过：独立格式校验、结构审计（含 B5 悬空/连通性、C5 朝向、C6 玩家尺度可达、C7 楼梯真实性、C8 入口比例/对齐/显眼度、E5 精美度、E6 原创声明、E7 场地覆盖率、E8 审美评分表、E9 体量造型/核心方盒/长平墙、E10 建筑密度与数量）、预览自查、`review_gate` 交付审查闸门。任何 FAIL 必须修复并重跑全部下游检查；不得跳过、不得只写“看起来没问题”，不得带问题交付。
14. **只声明验证过的事。** 没有在真实 Minecraft 客户端加载实测，就写明“尚未游戏内实测，以上为格式与结构层面验证”。
15. **复用工具库。** 技能基目录（skill 工具返回的 Base directory）下的 `scripts/mcgen` 负责 .litematic 编解码、渲染、朝向/曲线/建筑助手与审计原语；不要每个项目重写这些基础设施，也不要修改技能目录。

## 资源（相对技能基目录）

| 文件 | 内容 |
|---|---|
| `references/style-catalog.md` | 多种建筑类型/风格的设计要素、体量策略、支承风险与材质配色 |
| `references/architecture-rationality.md` | 建筑合理性与审美提升：真楼梯/假楼梯、门与拱门比例/对齐（门可选）、入口显眼度、玩家尺度通行、悬空装饰 B5、10 维审美评分表 E8 与客观交叉核对、确定性去方盒化审计 E9、非矩形建筑助手、透视预览、反例→正例对照 |
| `references/block-palette.md` | 全方块与流体语汇：方块状态语法、楼梯/台阶/门/栅栏/玻璃板/植被/灯具/红石/流体等常用状态写法与注意点 |
| `references/design-guide.md` | 通用设计方法：体量、落地支承、比例、全方块运用、精美度打磨、场地饱满、朝向安全、去方盒化、艺术与场地融合、预览自查 |
| `references/case-potala.md` | 从真实布达拉宫风格山城会话提炼的案例与教训（4 轮迭代） |
| `references/litematic-format.md` | NBT 结构、字段、位打包、版本与调色板规则 |
| `references/quality-checklist.md` | 严格验收清单、检查编号与交付闸门要求 |
| `references/mcgen-api.md` | `mcgen` 工具库 API 与命令行用法 |
| `scripts/mcgen/` | 体素 `Grid`、`.litematic` 读写/校验、渲染、审计原语（含朝向审计/覆盖率）、朝向安全助手 `shapes`、曲线造型助手 `curves`、分区助手 `split` |
| `scripts/style_memory.py` | 轻量风格记忆：`list` / `remember` / `forget` / `path` |
| `scripts/split_litematic.py` | 大型结构分区：把一个 `.litematic` 切成带编号+坐标标注的多块投影，并输出 `分区清单.json`、`分区说明.md` |
| `scripts/review_gate.py` | 交付审查闸门：格式 + 审计证据 + SHA 对应 + 预览 |
| `scripts/validate_litematic.py` | 独立格式校验命令行 |
| `scripts/example_house.py` | 可运行示例：完整走通生成→校验→审计→预览→闸门 |
| `scripts/scaffold.py` | 新项目骨架生成器（默认中文产物名） |

运行环境：Python 3.10+，numpy、Pillow（渲染用）。可用 `load_workspace_dependencies` 找自带这些库的 Python，或系统 python。

## 工作流程

### 0. 风格记忆（轻量、只作背景、不做推荐偏向）

先运行 `python "<基目录>/scripts/style_memory.py" list` 读取少量历史风格记录（没有记录就跳过，不要提）。

- 记忆里只存：风格名、建筑类型、几个关键词/配色/备注、时间。脚本自动限制条数（≤24 条），不要写长文，也不要存与建筑无关的信息。
- **记忆只用来保持多样性、避免重复，不作为默认或首选项**：开场提问的风格选项要均衡覆盖多种类型（例如 4–6 个差异明显的方向），**不要每次都把用户上次提过的风格放在第一位或设为推荐**；如果记忆显示最近做过某风格，可以优先提供不同风格的选项；只有用户明确说“按我以前的偏好/老样子/随便你定”时才可引用记忆。
- 用户确认设计并完成交付后，用 `remember` 追加一条简短记录：`python "<基目录>/scripts/style_memory.py" remember --name "风格名" --kind "建筑类型" --tags "关键词1,关键词2" --palette "主色,点缀色" --notes "一句话特征" [--size "XxYxZ"]`。用户要求不要记或删除时，用 `forget --name ...` / `forget --all` 尊重其意愿。

### 1. 开场设计访谈（强制，写代码前完成；目标版本每次必问）

**第一次回复就调用 `ask_user_question`**，一次问清（每题给可选项，允许用户自定义；问题要短）：

| 问题 | 选项示例 |
|---|---|
| **目标 Minecraft 版本？（每次必问）** | 1.21.x 各小版本、26.3、「其他/自定义」；说明版本决定 DataVersion 与可用方块/状态，**不得跳过、不得默认沿用**；确认后核对 DataVersion（本包仅验证 26.3=5023，其他版本须查官方数据/存档 level.dat，不能确认就如实说明并先与用户确认） |
| 想生成什么建筑 / 什么风格？ | 给 4–6 个**均衡多样**的选项（藏式宫堡、中式宫殿/寺庙、欧式城堡/教堂、现代高楼、塔/桥/园林、幻想建筑、其他/自定义），不因历史记忆偏向某一风格 |
| 三轴尺寸？**X=东西宽、Y=高（y=0 为底）、Z=南北长** | 任选常用档 + 自定义；说明单位是格、留空请我建议 |
| 原创设计还是参考复刻？ | 原创风格化（推荐）/ 按我提供的底稿（需附文件/链接）/ 想要某类参考（先调研、做原创） |
| 需要内饰和园林吗？ | 精细内饰 + 园林 / 只要外观 / 简单内饰 |
| 交付文件名？ | 默认 `<建筑名>_<X>x<Y>x<Z>.litematic`（中文名，可改） |

输出格式默认 `.litematic`（可问是否可改）。**版本不是默认项——必须每次都问**。信息不足就再问清楚，不要臆造。

**设计确认单**：拿到回答后，先用不超过 12 行写出“目标版本与 DataVersion + 风格定位 + 参考来源（如有）+ **用户原始设想复述（不可修改的结构硬约束：整体形状/轮廓/分区/布局/轴向/尺寸，如“环形、中间大岛、外面一层层圆环”）** + 体量清单（各体量的 x/z 范围与 y 范围、支承来源）+ 尺寸/轴向 + **在用户设想结构内的场地布局与饱满度计划（哪些地方做什么建筑/景观）** + 内饰/园林范围 + 文件名”，用 `ask_user_question` 或正文请用户确认；**用户确认后才开始写生成代码**（除非用户明确说“不用确认直接做”）。设计或需求中途有重大变更，先回来更新确认单。生成前和交付前都要对照硬约束逐条核对：结构有没有被“饱满度/精美度”改动。

### 2. 网络调研参考，但不照搬

当用户想要具体风格、建筑类型、年代/地区，或提到某建筑/作品作为参考时：

1. 用 `web_search`（可多组关键词、中英文都试）检索：建筑特征、轮廓比例、立面构图、材质与配色、装饰母题、室内陈设、园林景观、该风格常见的错误/俗套。
2. 需要细节时用 `web_fetch` 读 2–3 个可信来源（维基/建筑史/设计解析等），提炼可落地的**设计原则**（如“哥特教堂：中殿侧廊、飞扶壁、玫瑰窗、双塔、铜绿尖顶”），不要下载或抄录具体蓝图、现成投影或逐块布局。
3. 把提炼结果写进设计确认单的“风格定位 + 参考来源”（标题/链接）；交付说明中列出参考来源并注明**原创设计**。
4. 用户若要求直接照着某作品/某个投影复制：说明只能参考其风格做原创，或用户须提供可信底稿才复刻。

**调研失败与降级（很常见，别死磕）**：
- 搜索报错（如 `engine "bing" returned 0 results`、`ddg-lite timed out`）→ 换更短、更具体的关键词重试最多 1–2 次，或改用 `web_fetch` 直接访问已知可靠页面；不要反复调用同一个失败引擎/同一 URL 浪费回合。
- 抓取报错：`SSRF blocked: ... resolves to private address`（本机 DNS/代理把域名解析到内网或保留地址，如 en.wikipedia.org → 2001::1）、`challenge header (HTTP 403, cf-mitigated: challenge)`（Cloudflare 反爬，如 britannica.com）、超时/证书/连接失败 → **换其他来源域名**（如 minecraft.wiki / zh.minecraft.wiki / 官方文档 / 可访问的百科或设计站），只引用实际成功取回或搜索结果中确有摘要的来源；抓不到就不要编造内容或来源。
- 优先尝试较稳定的来源：`minecraft.wiki`、`zh.minecraft.wiki`（版本与 DataVersion 页面本次会话实测可取回）；搜索摘要不足以支撑细节时，可基于自身建筑史知识 + 内置 `style-catalog.md` 推导，但要在交付中如实写明“网络调研部分失败，未获取到的细节来自通用知识/内置目录”。
- 用户不需要调研、网络不可用或连续 2 次尝试仍失败 → 停止调用网页工具，用 `references/style-catalog.md` 与通用建筑知识继续原创设计，并在 E6/交付说明写明“网络调研受限/未做网络调研，基于内置风格目录原创”；**绝不能让网页失败阻塞整个建筑任务**。
- 调研结果只作灵感，**不得逐块照搬**。

### 3. 朝向安全与设计（按 shapes + block-palette + style-catalog + design-guide）

**朝向敏感方块禁止手写状态字符串，统一用 `from mcgen import shapes` 的助手生成：**

| 方块 | 助手 | 朝向规则（务必记住） |
|---|---|---|
| 单块楼梯 | `shapes.stairs(g, x, y, z, base, toward, half="bottom", shape="straight")` | `toward` = 全方块/高侧方向；bottom 楼梯它就是**上坡方向**（north = -Z、east = +X…）。写法示例：`stone_brick` + `toward="north"` → `stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]` |
| 直跑楼梯段 | `shapes.stair_flight(g, x, y, z, toward, steps, base, across="x", width=3)` | 生成从低到高、每步沿 `toward` 前进 1 格并升高 1 格、facing 全部等于 `toward` 的楼梯跑。**U 形/镜像双跑/对向台阶的每一跑分别调用，各自传自己的上坡方向**（例如左跑 `toward="north"`、右跑回来 `toward="south"`），绝不能两跑照抄同一个 facing——这正是“有的楼梯对、有的错”的根因 |
| 台阶/半砖 | `shapes.slab(g, x, y, z, base, kind="bottom")` | `kind` = bottom/top/double |
| 门 | `shapes.door(g, x, y, z, base, facing, hinge="left", open=False)` | 一次放好 y（lower）与 y+1（upper）两格，facing/hinge/open/powered 完全一致；`facing` = 放置时玩家面朝方向 |
| 活板门 | `shapes.trapdoor(g, x, y, z, base, facing="north", half="top")` | `facing` = 合页/贴附侧方向；`half` = top/bottom |
| 床 | `shapes.bed(g, x, y, z, base, facing)` | 脚在 (x,y,z)，头在 `+facing` 方向相邻一格，facing 相同 |
| 两格高花 | `shapes.tall_plant(g, x, y, z, base)` | 自动放 half=lower + half=upper；支持 sunflower/lilac/rose_bush/peony/tall_grass/large_fern/pitcher_plant |
| 原木/柱/铁链（axis） | `shapes.axis_fill(...)/shapes.pillar(g, x, z, y0, y1, base)` | 竖直柱用 `axis=y`，东西向梁 `axis=x`，南北向梁 `axis=z` |

其他朝向类（告示牌/旗帜 rotation、铁轨 shape、含朝向的装饰方块如铁砧/避雷针/末地烛 facing 等）：按 `block-palette.md` 写全属性并核对方向；**生成后必须运行 `audit.orientation_audit(g)`**（C5）：检查楼梯 facing 与几何是否一致（bottom 楼梯在 facing 方向同层或上一层应有实体/台阶/平台；top 为镜像判据）、门上下配对、床 foot/head 配对、高花上下配对、属性是否写全。`problems` 必须为 0；逐条按 `samples` 修正后再重跑全链。确有特殊装饰朝向时在 `allow=[(x,y,z), ...]` 中列明并在审计 detail 说明。

**曲线造型（去方盒化）用 `from mcgen import curves`**：`curves.cylinder` 圆塔（可空心放螺旋梯）、`curves.cone_roof` 圆锥/攒尖顶、`curves.dome` 半球穹顶、`curves.layered_dome` 自定义半径序列（洋葱顶/钟形顶，向上变宽时 `check_monotonic=False` 并另行补支承）、`curves.arch_offsets(width,height,style="round"|"pointed"|"flat")` 拱窗/拱门掩码、`curves.disc_offsets` 圆盘偏移（圆形花坛/环形铺装/环形屋檐）。圆环屋檐的楼梯用 `shapes.stairs_toward_point(g,x,y,z,base,中心x,中心z)` 让 facing 自动指向圆心/上坡方向。

- 先读 `references/style-catalog.md` 里对应风格的要素，以及 `references/block-palette.md` 的方块语汇；不确定就向用户确认风格细节。
- 从下往上设计：地形 → 地基/台基 → 墙体（含壁柱/窗框/腰线层次） → 楼板与内墙 → 屋顶与出檐 → 装饰与灯光 → 室内陈设 → 园林景观。**每块体量先确保落地或有支承**，再做立面装饰。
- **全方块运用**：有意识地混合完整方块与形状方块/流体/植被/灯具/功能装饰方块——楼梯做坡屋顶与檐口线脚、台阶做腰线与栏杆压顶、墙/栅栏/玻璃板做栏杆与漏窗、门与活板门做真实入口、地毯/旗帜/告示牌/花盆/灯串做陈设、水/熔岩做水景；**铁砧（铁匠铺/庭院）、避雷针（塔顶/屋脊）、末地烛（灯柱/壁灯/祭坛）、钟（门楼/钟楼）、酿造台/炼药锅/砂轮/切石机/锻造台/制图台/制箭台/织布机/堆肥桶/蜂箱/讲台/附魔台/重生锚/头颅/龙首/陶罐/物品展示框/盔甲架**等能建筑的方块都可以且应当按场景使用，不要自我设限。形状方块同样要参与支承审计（见 checklist），不要用它替代承重结构。
- **场地饱满（在用户设想的结构之内）**：不要把建筑做成空旷孤岛，但**先锁定用户设想的结构硬约束（形状、轮廓、分区、布局、轴向、尺寸）**，只在其允许的范围内做场地规划。例如用户要圆环，就在整条环带上寻找合适位置布置建筑群与景观、把环带尽量用起来，而不是把圆环改成方形或删掉环带。主体建筑之外，把剩余可建区域尽量安排成配楼/塔楼/连廊/院墙/门楼/庭院/广场/露台/台阶/码头/集市/仓房/园林/水景/雕塑/绿化带等；布局紧凑但不失层次。**量化参考目标**：地面层非空气覆盖率 ≥90%（铺装/水体/绿化都算），地上列覆盖率 ≥65%（推荐 ≥75%）；用 `audit.coverage_audit(g, ground_y=...)` 检查并写入 E7 审计 detail。达不到时先在不改结构的前提下增加体量与景观；若仍受用户设想结构限制，以用户设想为准，在 E7 detail 写明“受用户结构设想约束，覆盖率 X%”，**不得改结构凑数**。
- **去方盒化与反机械重复（必做，见 design-guide 第 13 节）**：不要交出一群“方盒+三角顶”的克隆房子。平面至少用 L/U/T/十字/凸字形、翼楼、门廊、角楼、圆塔、切角、半圆后殿；屋顶至少混合 2 种以上形式（弧线坡顶/圆锥顶/穹顶/洋葱顶/重檐/多山墙/老虎窗/尖塔/平屋顶露台），用楼梯、台阶做檐口线脚与檐下层次；立面加勒脚、壁柱/扶壁/半木构架、腰线、檐口、窗楣窗台、拱窗/玫瑰窗/圆窗、门廊、阳台、铁艺栏杆、灯笼、铁砧/避雷针/末地烛/钟等；**禁止整面墙等距复制同款方窗、禁止大面积高对比 1×1/2×2 棋盘格铺地、禁止相邻建筑直接复制粘贴**；广场用低对比混色/环形/放射/带状镶边/中央徽章等有设计感的铺装。每个主要建筑至少写 2–3 个非方盒特征。
- **艺术发挥与场地融合（见 design-guide 第 14 节）**：在用户结构硬约束内大胆发挥艺术细胞。场地不是空白画布上摆方盒：环形/弧形场地上的建筑用 `curves.annulus_offsets`/`curves.arc_offsets`/`disc_offsets` 做弧形、扇形、环形平面与弧形回廊/台地/花坛，沿切线或放射方向组织；有高差就做梯田台地、挡土墙、台阶、坡道、拱桥、露台；每个建筑底部用勒脚/基座/铺装/花坛/绿化与地形衔接，**禁止孤立方形平台直接放在草地/草坪上**。主动设计地标焦点（主塔、穹顶大殿、钟楼、喷泉、观景台）、非对称构图、多样屋顶与材质色彩节奏、主题分区（集市/神殿/学院/花园/码头/工坊/观星台），让成品像完整的艺术场景而非规划图上的方块。
- **精美度打磨**（核心要求，至少一整轮）：第一版生成后亲自看预览，逐项检查——轮廓是否有主次和高潮、是否还是方盒？体量是否有收分/退台/进深（至少 2–3 格层次，不是一张平面贴图）？屋顶是否有曲线/层次/变化？材质与配色是否克制而有层次？装饰母题（拱券、柱头、檐口、窗格、宝顶、雕饰）是否统一且有节奏？窗格/花坛/灯柱是否机械重复？地面是否出现难看的棋盘格？灯光是否形成氛围？室内是否按功能布置？园林/周边是否完整？**有没有大片空地与未利用的可建区域？** 找出最粗糙的 3–5 处并改掉，重跑全链；条件允许再做第二轮。不得把“能生成”当“够精美”。

### 3.5 建筑合理性与审美提升（C6/C7/C8/E8，必读 `references/architecture-rationality.md`）

不同 AI 审美不一，但合理性与审美可以量化。生成时必须用下列助手，交付前必须跑对应审计：

```python
from mcgen import Grid, shapes, audit, render

# 真楼梯：6 级、3 格宽、向东上、每级下方阶梯状梯梁、顶部 1 格平台、自动清出 2 格净空
shapes.staircase(g, 11, 5, 13, "east", steps=6, width=3, base="oak",
                 support="stone_bricks", landing_depth=1, landing_base="oak_planks",
                 railings=False, clear_headroom=True)

# 比例协调且居中的大门：门是可选的！宽门默认 gate="auto" → 敞开拱门/门廊（不放门）
shapes.grand_entrance(g, center=15.0, y0=5, wall_coord=9, width=5, height=7,
                      axis="x", facing="south", style="pointed", frame_base="stone_bricks")
# 窄门洞放双开门就明确 gate="doors"；宽大拱门想要铁栅/闸门用 gate="bars"
shapes.grand_entrance(g, center=16.0, y0=5, wall_coord=9, width=2, height=3,
                      axis="x", facing="south", style="round", gate="doors", door_base="spruce")

# B5 悬空/游离装饰审计（problems 必须 0；浮空岛用 allow_floating_boxes/allow_ungrounded_large 声明）
attach = audit.attachment_audit(g)

# E9 确定性体量造型/核心方盒/长平墙审计（主建筑非方盒/核心非方盒/无长平墙/立面进深>=2/无克隆）
geo = audit.building_audit(g, {"主殿": (20, 70, 5, 55, 30, 100), "图书馆": (80, 120, 5, 40, 30, 80)})
# E10 建筑密度与数量审计（允许范围内尽量做建筑；allowed_mask 可限定用户允许区域如环带）
dens = audit.building_density_audit(g, buildings_dict, allowed_mask=None)
# 非矩形平面/屋顶/凸窗助手示例：L 形平面
offs = curves.l_shape_offsets(20, 16, 8, 7, "ne")
shapes.footprint_floor(g, offs, ox, oz, y_floor, "stone_bricks")
shapes.footprint_walls(g, offs, ox, oz, y_floor + 1, y_floor + 6, "oak_planks")
shapes.bay_window(g, wall_x, y0, z_center, "east", width=5, depth=2, height=5,
                  wall_material="oak_planks", glass_material="glass")

# C6 玩家尺度可达（seeds/targets 为脚部坐标 (x,y,z)）
walk = audit.walkability_audit(g, seeds=[(16, 5, 8)], targets=[(18, 11, 14), (22, 11, 18)])
# C7 楼梯真实性（净空/平台/梯梁/宽度/无实心假楼梯）
stairs = audit.stair_audit(g)
# C8 入口比例/走廊连续性/显眼度
ent = audit.entrance_audit(g)
# E8 审美评分表：10 维各 1-5 分 + 具体证据；单项>=3、均分>=4.0
rubric = audit.aesthetic_rubric(g, scores, evidence, building_report=geo)
```

- **无悬空装饰铁律（B5）**：桌面摆件必须放在桌面上，吊灯必须用灯笼或链条连到天花板，壁挂物贴墙；禁止悬浮方块/地毯/蜡烛/家具。`attachment_audit(g)` problems 必须 0；浮空岛等用户同意的悬浮结构用 `allow_floating_boxes=[(x0,x1,y0,y1,z0,z1), ...]` 或 `allow_ungrounded_large=True` 显式声明。
- **楼梯铁律**：室内/通行楼梯必须用真楼梯方块（bottom `*_stairs`），宽 ≥3（服务梯 ≥2，禁止 1 格），每级上方 2 格净空、下方有支撑、顶层同层平台、底层可站立地面；**禁止实心方块堆成的阶梯楔形墙/假楼梯**（C7 会报 `solid_wedge_stair`）。实心阶梯只可做室外台地/看台/屋顶装饰，并用 `stair_audit(g, allow_solid_wedges=[...])` 登记说明。上层楼板必须在楼梯投影处开楼梯井。
- **入口与门铁律**：大拱门/大开口/大拱窗（含玻璃填充）不能只放小门（C8 `small_door_in_large_opening`）；**门是可选的、怎么好看怎么来**——宽大拱门/门廊优先敞开（`gate="open"`，`grand_entrance` 的 `auto` 对宽门默认 open）或铁栅/闸门（`gate="bars"`）或自定义宽大双开大门，窄门洞才放双开门（`gate="doors"`，建议宽 2–3）；**禁止同一门洞并排 ≥5 扇单格门**（C8 `door_row_overuse`）；门必须与拱门/开口/立面中轴居中（C8 `door_misaligned_with_opening`）；门宽与走廊匹配（C8 `narrow_entrance`）；主入口居中显眼，角落入口可保留但必须有灯/旗帜/招牌/门廊等标识（C8 `hidden_entrance_unmarked`）；门 2 高、成对、下方有地板。
- **玩家尺度**：1×1.8 玩家，主走廊净高 ≥3 净宽 ≥3（推荐 4），门洞 ≥2 高；家具不堵门/楼梯口/走廊；C6 `unreached=0`。
- **去方盒化硬指标（E9）**：登记每栋主建筑 `geo = audit.building_audit(g, {"名称": (x0,x1,y0,y1,z0,z1), ...})`，`boxy_buildings`、`flat_facade_buildings`、`repetitive_pairs` 必须全为 0。bbox 紧贴建筑自身（y0 取建筑自己的地基/地板层，不含周围地形/广场/草坪；否则 footprint 会变成矩形；必要时用 `footprint_y`）。平面改用 `curves.l_shape_offsets/u_shape_offsets/t_shape_offsets/cross_offsets/octagon_offsets` + `shapes.footprint_floor/footprint_walls`；屋顶用 `gable_roof/hip_roof/cylinder/cone_roof/dome/layered_dome`；立面用 `bay_window/stepped_terrace`、角塔、门廊、半圆后殿、翼楼等做 ≥2 格进深。**不要多栋主建筑共用同一矩形/相同平面模板换色复制**（E9 `repetitive_building_shape`）。
- **建筑密度与数量（E10）**：在允许范围内尽量做建筑——`dens = audit.building_density_audit(g, buildings_dict, allowed_mask=允许区域掩码)`，`built_ratio ≥ 0.30`（推荐 ≥0.40）、`building_count ≥ min_buildings`，problems 必须 0；不够就在允许范围内补配楼/殿堂/学院/工坊/仓房/民居/塔楼/亭阁/商店/码头仓等真实建筑（且通过 E9），不要只铺草坪/广场/树林，也不要改用户结构设想。
- **两轮迭代**：第一轮合理性（B5/C6/C7/C8/E9/E10 修到 0）→ 第二轮审美（填 E8 并传 building_report=geo 交叉核对，挑最低分的 2 项用具体改造提升，再重跑全链）。E5 detail 写明两轮各改了什么。
- **透视自查**：用 `render.render_perspective(g, out, eye=..., target=..., width=640, height=400)` 生成至少 3 张入口/楼梯/大厅的玩家视角近似透视图，用 `read_image` 亲自看：楼梯是不是真台阶、净空够不够、门与拱比例、入口显眼度、走廊连续、是否空旷/过挤。

### 4. 初始化项目与生成器

新项目先跑骨架生成器（自动生成中文文件名规则与技能脚本路径）：

```bash
python "<基目录>/scripts/scaffold.py" <项目目录> --name "布达拉宫风格山城" --size 300,256,500 --data-version 5023
```

生成的 `build.py` 已把技能 `scripts/` 加入 `sys.path`。也可直接写脚本：`sys.path.insert(0, r"<基目录>/scripts"); from mcgen import Grid, shapes`。产物写到项目目录；不要改技能目录。配色与方块状态只用**用户本次确认的目标版本**中存在的方块；带属性的方块写全属性并按目标版本核对（本包验证过 **5023 = Minecraft 26.3**；其他版本 DataVersion 必须重新核对，不得沿用 5023）。

### 5. 独立格式校验（必须）

```bash
python "<基目录>/scripts/validate_litematic.py" "<结构文件.litematic>" --data-version 5023 --size X,Y,Z --save 格式校验报告.json
```

校验器重新解析磁盘字节流：DataVersion、Version=7、SubVersion=1、EnclosingSize、调色板与属性、位流长度 `ceil(N*bits/64)`、解码后的 TotalBlocks 一致性、无越界索引。细节见 `references/litematic-format.md`。

### 6. 严格结构审计（必须）

项目自己的 `audit.py`（照 `example_house.py` 的写法，用 `mcgen.audit` 原语）输出 `审计报告.json`，覆盖 `references/quality-checklist.md` 适用项，**必须包含检查编号**：`A1` 格式校验、`B1` 基础落地、`B3` 屋顶/主要水平体量支承、`B5` 悬空/游离装饰与连通性（`audit.attachment_audit(g)`，problems=0）、`C5` 朝向与配对一致性（`audit.orientation_audit(g)`，problems 必须 0）、`C6` 玩家尺度可达性（`audit.walkability_audit(g, seeds, targets)`，unreached=0）、`C7` 楼梯真实性（`audit.stair_audit(g)`，problems=0，实心假楼梯仅可显式 allow）、`C8` 入口比例/连续性/显眼度（`audit.entrance_audit(g)`，problems=0）、`E5` 精美度自查（detail 必须写明去方盒化措施——平面/屋顶/立面/铺地的变化、用了哪些 curves 造型、确认无大面积棋盘格与克隆建筑——并写明**艺术发挥与场地融合**做法：建筑如何顺应环形/弧线/地形、台地/挡土墙/台阶/坡道/露台/花坛绿化衔接、地标焦点与分区叙事、确认无孤立方盒平台直接摆草坪，以及两轮迭代改进）、`E6` 原创声明与参考来源（若调研失败如实写明降级）、`E7` 场地覆盖率（`audit.coverage_audit(g, ground_y=...)`，参考指标记录，并写明用户结构设想约束是否保持）、`E8` 审美评分表（`audit.aesthetic_rubric(g, scores, evidence, building_report=geo)`，10 维各 1–5 分 + 具体证据，单项 ≥3、均分 ≥4.0，且 objective 交叉核对通过）、`E9` 体量造型与核心方盒（`audit.building_audit(g, buildings)`，主建筑非方盒/核心非方盒/无长平墙/立面进深 ≥2/无克隆平面，boxy=flat=repetitive=0）、`E10` 建筑密度与数量（`audit.building_density_audit(g, buildings, allowed_mask=...)`，allowed_mask 限定用户允许区域，built_ratio ≥0.30、building_count ≥ min_buildings）；有室内时必须 `C3` 可达；有门/楼梯时 `C1`/`C2`；有水/熔岩等流体时 `D1`（用 `fluid_containment_audit`）。审计报告的 `sha256` 必须是**最终文件**的哈希。任何 FAIL 先修复，再重新生成并重跑所有检查。

### 7. 预览自查（必须）

`render.render_all` 生成 `预览/正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`（也可自定义其他剖面）；再用 `render.render_perspective` 生成至少 3 张玩家视角近似透视图（入口、楼梯、大厅/走廊，命名如 `预览/透视_入口.png`、`预览/透视_室内楼梯.png`、`预览/透视_大厅.png`），参数见 `references/architecture-rationality.md` 第 5 节。用 `read_image` 亲自查看：悬空/断层、头重脚轻、色彩失衡、形状方块与流体是否渲染异常、室内陈设是否在室内、**场地是否空旷/大片空白**、**建筑是否还是方盒+三角顶、屋顶是否全是直线、整排窗是否复制粘贴、地面是否大面积棋盘格、相邻建筑是否雷同**、**楼梯是否真台阶可走/净空是否足够/门与拱比例是否协调/入口是否显眼/走廊是否连续**。预览是近似配色渲染，不是游戏截图，不能显示楼梯朝向，因此朝向必须靠 `orientation_audit`（C5）保证；未知方块会渲染成品红，用 `render.missing_colors(g.palette)` 检查并给 `colors` 补色。发现形体、合理性、去方盒化或精美度问题就回去改，并重跑审计。

### 8. 交付审查闸门（必须）

```bash
python "<基目录>/scripts/review_gate.py" "<结构文件.litematic>" --data-version 5023 --size X,Y,Z --audit 审计报告.json --preview 预览 --out 交付审查报告.json
```

闸门检查：格式 OK、审计报告 `ok=true` 且无失败项、审计 `sha256` 等于最终文件、必备检查编号已 PASS（默认 `A1`、`B1`、`B3`、`B5`、`C5`、`C6`、`C7`、`C8`、`E5`、`E6`、`E7`、`E8`、`E9`、`E10`；有水/熔岩自动要求 `D1`；无 `--no-interior` 时要求 `C3`；可用 `--require` 追加 `C1,C2` 等）、G7 核对 E8 评分表（10 维齐全、各 1–5 分、单项 ≥3、均分 ≥4.0、每项有证据，且 objective 交叉核对通过：main_buildings≥1、boxy/flat/repetitive=0、inconsistencies 为空）、G8 核对 E9 几何审计数据（ok=true、problems=0、main_buildings≥1、boxy/flat/repetitive=0、buildings 非空）、G9 核对 E10 数据（ok=true、problems=0、built_ratio≥target、building_count≥min_buildings、land/built area>0）、预览目录有 PNG。输出 `交付审查报告.json` 且退出码 0 才算通过；否则按报告逐项修复重跑。**不得在闸门不通过时交付。**

### 9. 交付

用 `present` 交付最终 `<中文名>_<X>x<Y>x<Z>.litematic`、`交付审查报告.json`、`审计报告.json`、预览图（含透视预览）；正文给出：尺寸与轴向、**用户确认的目标版本与 DataVersion/格式**、非空气方块数、方块语汇亮点（用了哪些形状方块/流体/植被/灯具/功能装饰方块如铁砧/避雷针/末地烛）、主体体量与内饰层数、**场地与建筑密度数据（E10 建筑占地率/主建筑数/最少栋数，E7 地面/地上列覆盖率）与补建的建筑体量（说明未改用户结构设想）**、**艺术与场地融合亮点**、**朝向审计 C5 结果**、**悬空/连通性 B5 结果**、**合理性与审美结果：C6 玩家尺度可达、C7 楼梯真实性（真楼梯宽度/净空/平台）、C8 入口比例/居中/显眼度与门的选择、E9 体量造型指标（主建筑数/非方盒与核心非方盒/方盒与核心方盒 0/长平墙 0/重复对 0）、E10 建筑占地率与主建筑数量、E8 审美评分表均分与两轮迭代改进**、参考来源（如有）、通过项统计、验证声明（未游戏内实测如实说明）；若做了大型结构分区，再交付分区目录并说明各块编号/范围/偏移与拼法。交付后按“0. 风格记忆”追加一条简短记录（只记风格名/类型/关键词/配色/备注，不要用记忆代替下次必须询问的版本与尺寸；除非用户拒绝）。

### 10. 大型结构分区交付（按需/大型必做）

当结构任一边长 > 512 格、非空气方块超过约 150 万、用户要求分块、或单文件过大导致加载/渲染卡顿时，在**主文件通过全部审计与交付闸门之后**，把它切成多个带编号与坐标标注的独立 `.litematic`：

```bash
python "<基目录>/scripts/split_litematic.py" "out/<建筑名>_<X>x<Y>x<Z>.litematic" \
  --out "out/分区" --tile-size 256 --name "<建筑名>"
```

- 输出到 `out/分区/`：每块 `<建筑名>_分区01_X1_Y1-Z1_x0-255_y0-195_z0-255.litematic` 这样的文件（文件名自带分区序号、X/Y/Z 网格编号与原结构坐标范围，**一眼知道哪块是哪块**）；另生成 `分区清单.json`（每块 `file` / `bounds` / `offset` / `size` / `non_air` / `sha256` / `format_ok`）与 `分区说明.md`（分区表、俯视位置示意图、放置方法）。脚本会逐块重新跑格式校验，并核对各块非空气方块数之和等于源文件。
- **必须保留不分区完整版**：脚本只读取源文件，不删除、不移动、不改写它；完整的 `<建筑名>_<X>x<Y>x<Z>.litematic` 继续留在 `out/`，分区放在 `out/分区/`，两者分开存放。`分区清单.json` 的 `full_file` 记录完整版的路径与 sha256，`分区说明.md` 开头注明完整版位置。**不允许用分区替换完整版，也不允许把分区目录当完整结构交付。**
- 默认每块上限 `256×256×256`，可用 `--tile-size 128` 或 `X,Y,Z` 调整；默认把每块裁剪到自己的非空气包围盒（`--no-trim` 保留完整网格尺寸）；只输出有方块的分区（`--keep-empty` 可保留空块）。
- 所有 `offset` 都相对原结构原点 `(0,0,0)`；在 Minecraft + Litematica 中逐块加载，把每块放到对应的 `offset` 位置即可无缝拼回完整结构（可先放 1 块对齐原点）。`分区说明.md` 有表格和位置图。
- **交付时必须同时交付完整未分区主文件与 `分区/` 目录**：用 `present` 同时交付完整版 `.litematic`、`分区说明.md`、`分区清单.json` 以及各分区 `.litematic`；正文开头先写「完整未分区版：`<文件名>`（sha256 …）」，再写「分区块数：N」并逐块列出编号/文件名/覆盖坐标范围/放置偏移 offset、总尺寸与目标版本，说明完整版用于整体查看/留档/一次摆放、分区文件用于游戏内分块摆放。不得只交分区而省略完整版；主文件仍是审计与 `review_gate` 的对象。

## 中文命名规范

- 结构文件：`<建筑名>_<X>x<Y>x<Z>.litematic`，例如 `雪山城堡_200x120x300.litematic`、`布达拉宫风格山城_300x256x500.litematic`；用户指定了名字就照用（仍建议保留尺寸后缀）。文件名不含 `\ / : * ? " < > |`，少用空格。
- 预览：`预览/正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`。
- 报告：`审计报告.json`、`格式校验报告.json`、`交付审查报告.json`。展示给用户的标题、说明用中文。
- 分区：`<分区目录>/<建筑名>_分区NN_X列_Y层-Z行_x起-止_y起-止_z起-止.litematic` + `分区清单.json` + `分区说明.md`；分区目录默认 `out/分区/`（不要与主文件混放避免重复加载）。
