# @local/dsh-mc-builder

「建筑生成」Agent 预设 bundle：为 DSH 增加一个独立的 `mc-builder` 模式，内置 `mc-structure-builder` 技能与 `mcgen` 工具库，用于用代码生成 Minecraft `.litematic` 结构文件。适用于各种建筑类型与风格，不预设某一种建筑。**用户设想第一**——用户明确的整体结构/轮廓/形状/布局/轴向/尺寸是硬约束（如圆环就必须保持圆环，只能在环上找地方做建筑），饱满度、覆盖率与精美度都不得修改它。**每次开场必问目标 Minecraft 版本**；方块语汇不设限（任何能建筑的方块——完整方块、楼梯/台阶/墙/栅栏/门/活板门/玻璃板/地毯/灯具/植被/铁砧/避雷针/末地烛/钟/酿造台/炼药锅等——与水源、熔岩等流体都可用）；朝向敏感方块用 `mcgen.shapes` 助手生成并通过朝向审计 C5（修好楼梯 facing 与门/床/高花/柱轴等配对方向问题）；**去方盒化与艺术场地融合**——拒绝“方盒+三角顶”、复制粘贴同款方窗、大面积高对比棋盘格铺地、克隆建筑以及孤立方盒平台直接摆在草坪上，提供 `mcgen.curves` 曲线造型助手（圆塔/圆锥顶/穹顶/洋葱顶/拱窗/环形与弧形扇区），鼓励顺应环形/弧线/地形设计，用台地、挡土墙、台阶、坡道、拱桥、露台、花坛绿化衔接，发挥艺术构图与分区叙事；在不改用户设想结构的前提下要求场地饱满（`coverage_audit` E7 量化并记录结构约束）；**大型结构可自动分区且必须保留完整未分区版**——`scripts/split_litematic.py` 只读地把一个 `.litematic` 切成多个带分区编号、网格坐标与原结构坐标范围标注的独立投影文件，原完整文件原样留在 `out/`，分区放 `out/分区/` 并输出 `分区清单.json`（含 `full_file` 完整版信息与每块放置偏移 offset）与 `分区说明.md`；交付时完整版与分区一起给，不得只交分区；追求极致精美（至少一轮看预览打磨）；可按用户想要的风格先网络调研、提炼语汇后做原创设计，不照搬现成作品（网页失败时按技能指引换源/降级，不卡死、不编造来源）；内置轻量风格记忆（只作背景参考、保持多样性，不做默认推荐）。**建筑合理性与审美提升（跨模型通用）**——新增确定性审计 C6 玩家尺度可达（门→室内→楼梯→二层，unreached=0）、C7 楼梯真实性（真楼梯方块/宽度/净空/平台/梯梁，检测并禁止实心阶梯状假楼梯）、C8 入口比例/走廊连续性/显眼度（禁止大拱门塞小门、宽走廊窄入口、无标识暗角入口），以及 E8 十维审美评分表（每项 1–5 分 + 具体证据，单项 ≥3 均分 ≥4.0，闸门 G7 独立核对）；新增助手 `shapes.staircase`（真楼梯）、`shapes.archway`（拱门洞）、`shapes.double_door`（同宽多扇大门）与 `render.render_perspective` 玩家视角近似透视预览，配合两轮迭代法（先修合理性再提审美）另外新增 **B5 悬空/游离装饰审计**（`audit.attachment_audit`，禁止桌面/半空漂浮的方块、地毯、蜡烛、家具等无支撑装饰，浮空岛需显式声明），并强化 **C8 入口审计**：不仅检查大拱门/大开口，也检查大拱窗/玻璃彩窗下的过小门，新增门与拱门/开口中心偏移检测（`door_misaligned_with_opening`）；新增 `shapes.grand_entrance(center=..., width=..., height=..., gate="doors"|"bars"|"open", frame_base=...)` 新增 **E9 确定性去方盒化审计**（`audit.building_audit`）：登记每栋主建筑，自动量 footprint 矩形度/四角占用（方盒平面直接 FAIL）、立面 2–3 格进深（平立面 FAIL）、建筑间归一化 footprint 相似度（IoU≥0.90 的克隆模板 FAIL）；E8 自评必须传入 E9 的 `building_report` 做客观交叉核对，闸门新增 G8 校验 E9、G7 校验 E8 的 objective 与自评一致性。E9 进一步加入**核心体量检测** `boxy_core`：用形态学开运算剥离角塔/凸窗/小门廊，若剩下的核心 footprint 仍是纯矩形（即“长方体主体+四角圆塔/凸窗”），直接 FAIL；立面进深只量墙面中段 60%，角塔/端部凸出不能刷高平墙深度。新增非矩形建筑助手：`curves.l_shape_offsets/u_shape_offsets/t_shape_offsets/cross_offsets/octagon_offsets`、`shapes.footprint_floor/footprint_walls/gable_roof/hip_roof/bay_window/stepped_terrace`；**E10 建筑密度与数量审计**（`audit.building_density_audit`）：要求在用户设想允许范围内尽量做建筑（不要只摆几栋大房子配大片草坪/广场/树林）——建筑 footprint 并集占可建陆地（有非空气方块的列，可用 `allowed_mask` 限定允许区域如环带）≥0.30（推荐 ≥0.40），主建筑数 ≥ `min_buildings`（约每 1.2 万格陆地 1 栋），闸门 G9 校验；E9 同步强化为 v3：footprint 取最大 4-连通分量，新增核心方盒 `boxy_core`（剥离角塔/凸窗后核心仍为纯矩形即 FAIL，拦截“长方体主体+四角圆塔”）与长平墙 `flat_wall`（墙面连续同一外缘 ≥40 格即 FAIL，不误伤正常 18–26 格 L/U 翼墙；要求每隔 4–6 格做 2–3 格进深的壁柱/扶壁/凸窗/退台）。`shapes.grand_entrance` 对宽大拱门默认 `gate="auto"` → **不放门**（敞开拱门/门廊），门完全可选，C8 新增 `door_row_overuse` 拦截一排 ≥5 扇单格门的“栅栏门”。

## 内容

- `cordis.patch.yml`：插入预设行 `preset-mc-builder`（`config.id: mc-builder`，名称「建筑生成」，order 7）。人格要求：开场先读轻量风格记忆（只作背景、不偏向推荐），再 `ask_user_question` **每次必问目标版本**及风格/X-Y-Z 尺寸/原创或复刻/内饰与园林/文件名；有具体参考对象时先网络调研、只学设计语汇不照搬；设计确认单经用户确认后才生成；朝向敏感方块必须用 `mcgen.shapes` 助手；场地要饱满、追求精美并做打磨迭代；交付必须通过格式校验、结构审计（含 C5 朝向、E5 精美度、E6 原创声明、E7 场地饱满度）、预览自查与 `review_gate` 闸门；产物默认中文文件名。
- `skills/mc-structure-builder/`：技能正文、参考文档（风格目录、全方块与流体语汇 `block-palette.md`、建筑合理性与审美提升 `architecture-rationality.md`、通用设计指南含去方盒化与艺术场地融合、布达拉宫案例复盘、格式、验收清单、mcgen API）、`mcgen` 库（含朝向安全助手 `shapes.py`、曲线造型助手 `curves.py`、分区助手 `split.py`）与脚本（`review_gate.py`、`validate_litematic.py`、`split_litematic.py`、`example_house.py`、`scaffold.py`、`style_memory.py`）。
- `locale/`、`icon.svg`、`docs/DETAIL.md`：插件管理中的展示信息。

## 安装

在 DSH 中用插件管理安装本目录（`plugin_manager` 的 `install_bundle` 或 **Plugins → Add plugin** 选择本地目录）。安装后新建会话，在预设选择器中选择 **建筑生成**。现有会话保持原预设；请新建会话验证。

## 自测

```bash
python skills/mc-structure-builder/scripts/example_house.py --out 示例输出
```

应输出 `DEMO OK` 与 `REVIEW GATE PASS`，并生成中文命名的 `示例输出/示例小屋_33x24x33.litematic`、`示例输出/审计报告.json`、`示例输出/交付审查报告.json`、`示例输出/预览/*.png`。

## 说明

- 仅验证过 Minecraft 26.3（DataVersion 5023）/ Litematica v7.1 的格式；未在游戏客户端实测。
- 全方块/流体状态按目标版本书写，离线校验只检查语法与结构，不能判断方块 ID/属性是否存在于该版本；换版本时请先核对。
- 风格记忆默认存于 `~/.dsh/mc-builder/style-memory.json`（最多 24 条；沙箱不可写时回退到工作区 `.dsh/mc-builder/style-memory.json`；可用 `MC_STYLE_MEMORY` 指定）。可用 `scripts/style_memory.py list/remember/forget` 查看、追加或删除。
- `bundledSkillDir` 优先按 bundle 自身补丁的 `baseUrl` 定位 `skills/`，其次 `$DSH_PROFILE_DIR/node_modules/@local/dsh-mc-builder/skills`，最后 `~/.dsh/profiles/<profile>/node_modules/...`。

## 许可证

Copyright (C) 2026 WHATAE86

本项目采用 **GNU General Public License v3.0（GPL-3.0-only）** 授权，完整条款见 [LICENSE](LICENSE)。您可以在许可证条款下自由使用、修改和再分发本项目；分发修改版本时须同样以 GPL-3.0 开源并提供对应源码。
