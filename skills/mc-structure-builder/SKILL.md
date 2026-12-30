---
name: mc-structure-builder
description: 用代码生成 Minecraft 结构/投影文件（.litematic，Litematica）的通用方法与工具库，适用于任何建筑类型：开场需求访谈（建筑类型/风格/X-Y-Z 三轴尺寸/原创或复刻/内饰/文件名）、体量与风格设计、mcgen 生成与独立格式校验、强制结构审计、离线预览、中文命名与交付审查闸门。当用户要求用代码建造或生成 Minecraft 建筑、投影、蓝图、结构文件，或说“设计/生成一个建筑”时使用。
---

# Minecraft 结构生成（mc-structure-builder）

适用所有建筑类型：宫殿、寺庙、城堡、现代楼、塔、桥、园林、幻想建筑等。**不预设任何风格**——风格、尺寸、内饰由用户在开场访谈中决定，再从 `references/style-catalog.md` 取对应风格的设计要点。

## 硬性约束（先读）

1. **先问再做。** 任何新建筑任务的第一步是调用 `ask_user_question` 工具做设计访谈（见下方“0. 开场设计访谈”），不得先写代码再问。用户只给了一部分信息时，问清缺项。
2. **不冒充写实复刻。** 没有可信底稿（现成投影/三维模型/测绘平立剖图）只能原创，并明确标注原创。尺寸本身不是底稿。
3. **严格审查、逐项证据。** 交付前必须全部通过：独立格式校验、结构审计、预览自查、`review_gate` 交付审查闸门。任何 FAIL 必须修复并重跑全部下游检查；不得跳过、不得只写“看起来没问题”，不得带问题交付。
4. **只声明验证过的事。** 没有在真实 Minecraft 客户端加载实测，就写明“尚未游戏内实测，以上为格式与结构层面验证”。
5. **复用工具库。** 技能基目录（skill 工具返回的 Base directory）下的 `scripts/mcgen` 负责 .litematic 编解码、渲染与审计原语；不要每个项目重写这些基础设施，也不要修改技能目录。

## 资源（相对技能基目录）

| 文件 | 内容 |
|---|---|
| `references/style-catalog.md` | 多种建筑类型/风格的设计要素、体量策略、支承风险与材质配色 |
| `references/design-guide.md` | 通用设计方法：体量、落地支承、比例、室内、水体、预览自查 |
| `references/case-potala.md` | 从真实布达拉宫风格山城会话提炼的案例与教训（4 轮迭代） |
| `references/litematic-format.md` | NBT 结构、字段、位打包、版本与调色板规则 |
| `references/quality-checklist.md` | 严格验收清单、检查编号与交付闸门要求 |
| `references/mcgen-api.md` | `mcgen` 工具库 API 与命令行用法 |
| `scripts/mcgen/` | 体素 `Grid`、`.litematic` 读写/校验、渲染、审计原语 |
| `scripts/review_gate.py` | 交付审查闸门：格式 + 审计证据 + SHA 对应 + 预览 |
| `scripts/validate_litematic.py` | 独立格式校验命令行 |
| `scripts/example_house.py` | 可运行示例：完整走通生成→校验→审计→预览→闸门 |
| `scripts/scaffold.py` | 新项目骨架生成器（默认中文产物名） |

运行环境：Python 3.10+，numpy、Pillow（渲染用）。可用 `load_workspace_dependencies` 找自带这些库的 Python，或系统 python。

## 工作流程

### 0. 开场设计访谈（强制，写代码前完成）

**第一次回复就调用 `ask_user_question`**，一次问清（每题给可选项，允许用户自定义；问题要短）：

| 问题 | 选项示例 |
|---|---|
| 想生成什么建筑 / 什么风格？ | 藏式宫堡、中式宫殿/寺庙、欧式城堡、现代高楼、塔/桥/园林、其他（自定义） |
| 三轴尺寸？**X=东西宽、Y=高（y=0 为底）、Z=南北长** | 任选常用档 + 自定义；说明单位是格、留空请我建议 |
| 原创设计还是参考复刻？ | 原创风格化（推荐）/ 按我提供的底稿（需附文件/链接） |
| 需要内饰和园林吗？ | 精细内饰 + 园林 / 只要外观 / 简单内饰 |
| 交付文件名？ | 默认 `<建筑名>_<X>x<Y>x<Z>.litematic`（中文名，可改） |

另外确认目标版本与输出格式（默认 Minecraft 26.3 / `.litematic`；用户提过就沿用）。信息不足就用推荐默认值并写明。

**设计确认单**：拿到回答后，先用不超过 10 行写出“风格定位 + 体量清单（各体量的 x/z 范围与 y 范围、支承来源）+ 尺寸/轴向 + 内饰范围 + 文件名”，用 `ask_user_question` 或正文请用户确认；**用户确认后才开始写生成代码**（除非用户明确说“不用确认直接做”）。设计或需求中途有重大变更，先回来更新确认单。

### 1. 设计（按 style-catalog + design-guide）

- 先读 `references/style-catalog.md` 里对应风格的要素；不确定就向用户确认风格细节。
- 从下往上设计：地形 → 地基/台基 → 墙体 → 楼板与内墙 → 屋顶与出檐 → 装饰。**每块体量先确保落地或有支承**，再做立面装饰。
- 常见风格各自的设计重心见 style-catalog；通用支承、比例、内饰规则见 design-guide；真实翻车案例见 case-potala。

### 2. 初始化项目与生成器

新项目先跑骨架生成器（自动生成中文文件名规则与技能脚本路径）：

```bash
python "<基目录>/scripts/scaffold.py" <项目目录> --name "布达拉宫风格山城" --size 300,256,500 --data-version 5023
```

生成的 `build.py` 已把技能 `scripts/` 加入 `sys.path`。也可直接写脚本：`sys.path.insert(0, r"<基目录>/scripts"); from mcgen import Grid`。产物写到项目目录；不要改技能目录。配色只用目标版本存在、状态安全的方块；优先无属性完整方块；目标版本 DataVersion 以实际存档/官方数据为准（本包验证过 **5023 = Minecraft 26.3**）。

### 3. 独立格式校验（必须）

```bash
python "<基目录>/scripts/validate_litematic.py" "<结构文件.litematic>" --data-version 5023 --size X,Y,Z --save 格式校验报告.json
```

校验器重新解析磁盘字节流：DataVersion、Version=7、SubVersion=1、EnclosingSize、调色板与属性、位流长度 `ceil(N*bits/64)`、解码后的 TotalBlocks 一致性、无越界索引。细节见 `references/litematic-format.md`。

### 4. 严格结构审计（必须）

项目自己的 `audit.py`（照 `example_house.py` 的写法，用 `mcgen.audit` 原语）输出 `审计报告.json`，覆盖 `references/quality-checklist.md` 适用项，**必须包含检查编号**：`A1` 格式校验、`B1` 基础落地、`B3` 屋顶/主要水平体量支承；有室内时必须 `C3` 可达；有门/楼梯时 `C1`/`C2`；有水时 `D1`。审计报告的 `sha256` 必须是**最终文件**的哈希。任何 FAIL 先修复，再重新生成并重跑所有检查。

### 5. 预览自查（必须）

`render.render_all` 生成 `预览/正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`（也可自定义其他剖面）。用 `read_image` 亲自查看：悬空/断层、头重脚轻、窗格机械重复、色彩失衡、室内陈设是否在室内。预览是近似配色渲染，不是游戏截图。发现形体问题就回去改，并重跑审计。

### 6. 交付审查闸门（必须）

```bash
python "<基目录>/scripts/review_gate.py" "<结构文件.litematic>" --data-version 5023 --size X,Y,Z --audit 审计报告.json --preview 预览 --out 交付审查报告.json
```

闸门检查：格式 OK、审计报告 `ok=true` 且无失败项、审计 `sha256` 等于最终文件、必备检查编号已 PASS（有水自动要求 `D1`；用 `--no-interior` 表示无室内）、预览目录有 PNG。输出 `交付审查报告.json` 且退出码 0 才算通过；否则按报告逐项修复重跑。**不得在闸门不通过时交付。**

### 7. 交付

用 `present` 交付最终 `<中文名>_<X>x<Y>x<Z>.litematic`、`交付审查报告.json`、`审计报告.json`、预览图；正文给出：尺寸与轴向、目标版本与格式、非空气方块数、主体体量与内饰层数、通过项统计、验证声明（未游戏内实测如实说明）。被纠偏的旧文件保留作对照但明确标注不再推荐加载。

## 中文命名规范

- 结构文件：`<建筑名>_<X>x<Y>x<Z>.litematic`，例如 `雪山城堡_200x120x300.litematic`、`布达拉宫风格山城_300x256x500.litematic`；用户指定了名字就照用（仍建议保留尺寸后缀）。文件名不含 `\ / : * ? " < > |`，少用空格。
- 预览：`预览/正面立面.png`、`预览/右侧立面.png`、`预览/俯视平面.png`、`预览/剖面_z{n}.png`。
- 报告：`审计报告.json`、`格式校验报告.json`、`交付审查报告.json`。展示给用户的标题、说明用中文。
