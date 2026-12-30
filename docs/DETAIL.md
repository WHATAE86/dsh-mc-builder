# 建筑生成模式

「建筑生成」是 DSH 的一个独立 Agent 预设（模式）。新建会话时选择它，就能得到专门用于 **用代码生成 Minecraft 建筑结构文件** 的助手：开场先问清你的设计意图，再按「设计确认 → 生成 → 独立格式校验 → 严格结构审计 → 离线预览 → 交付审查闸门 → 交付」的流程工作。面向各种建筑类型与风格（宫殿、寺庙、城堡、现代楼、塔、桥、园林、幻想建筑等），不预设某一种建筑。

## 开场会先问你（ask_user_question）

进入任何新建筑任务时，助手第一次回复会先结构化提问，至少确认：

1. 建筑类型 / 风格（给可选项，也可自定义）
2. 三轴尺寸：**X=东西宽、Y=高（y=0 为底）、Z=南北长**
3. 原创设计 还是 参考复刻（复刻需可信底稿）
4. 是否需要内饰与园林
5. 交付文件名（默认中文：`<建筑名>_<X>x<Y>x<Z>.litematic`）

拿到回答后先给出简短「设计确认单」（体量清单、支承、尺寸、内饰、文件名），你确认后才开始写生成代码。

## 严格审查

交付前必须全部通过，任何一项失败都要修复并重跑整条链，禁止带问题交付：

1. **独立格式校验**（`validate_litematic.py`）：重新解析磁盘字节流，核对 DataVersion、Litematica v7.1、尺寸、调色板、位流与方块计数。
2. **结构审计**（`mcgen.audit`，项目 `审计报告.json`）：必带编号 `A1` 格式、`B1` 基础落地（悬空列=0）、`B3` 屋顶/主要水平体量支承（缺口=0）；有室内必须 `C3` 可达；有门 `C1` 贯通、有楼梯 `C2` 净空；有水 `D1` 泄漏=0；预览 `E3`。每项都要有量化证据。
3. **预览自查**：生成并亲自查看 `预览/` 下的中文命名 PNG（近似配色，不是游戏截图）。
4. **交付审查闸门**（`review_gate.py`）：自动核对格式、审计全部通过、审计 `sha256` 等于最终文件、必备编号已 PASS、预览存在；输出 `交付审查报告.json` 且 PASS 才允许交付。

## 内置技能 `mc-structure-builder`

- `references/style-catalog.md`：多建筑类型/风格的设计要素、体量策略、支承风险与材质配色。
- `references/design-guide.md`：通用设计方法（体量、落地支承、比例、内饰、水体、预览自查）。
- `references/case-potala.md`：从真实布达拉宫风格山城会话（4 轮迭代、最终 R2 版审计 63/63）提炼的案例与事故数据。
- `references/litematic-format.md`：`.litematic` v7.1 的 NBT 字段、位打包、调色板与版本规则。
- `references/quality-checklist.md`：严格验收清单、检查编号与交付闸门要求。
- `references/mcgen-api.md`：工具库 API。
- `scripts/mcgen/`：体素网格、`.litematic` 写出/读取/独立校验、离线渲染、结构审计原语。
- `scripts/review_gate.py`、`scripts/validate_litematic.py`、`scripts/example_house.py`、`scripts/scaffold.py`。

## 中文命名

结构文件默认 `<建筑名>_<X>x<Y>x<Z>.litematic`（如 `雪山城堡_200x120x300.litematic`）；预览放 `预览/`（`正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`）；报告为 `格式校验报告.json`、`审计报告.json`、`交付审查报告.json`。

## 怎么用

1. 新建会话，在模式/预设选择器中选择 **建筑生成**。
2. 描述目标（想建什么、大概风格；尺寸可等它问）。
3. 回答开场提问、确认设计确认单。
4. 等待交付：结构文件、审计报告、预览图；在 Minecraft + Litematica 中加载实测由你完成。

## 已知限制

- 仅验证过 **Minecraft 26.3（DataVersion 5023）+ Litematica 0.29.3（格式 v7.1）**；其他版本需核对 DataVersion 与方块状态。
- 生成、校验与审计都在离线完成，**不等于游戏内加载实测**；离线预览不是游戏截图。
- 仅输出 `.litematic`；`.schem` / `.nbt` 需要另行扩展编码器。
- 技能自带的 `example_house.py` 可一键跑通「生成 → 格式校验 → 审计 → 预览 → 审查闸门」，输出 `DEMO OK` 且 `REVIEW GATE PASS`。
