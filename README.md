# Minecraft 建筑工坊 · 1.1.1

「建筑生成」是 DSH 的独立 Minecraft Java 投影设计预设。每次确认版本、尺寸、布局和留白，再用 Python 生成 `.litematic`。提供可复用的弧厅、宽拱、双开门、楼梯和屋顶。设计师决定风格与空间，脚本负责校验、预览和分区。

## 先用起来

1. 安装后在本机 DSH 侧栏底部、设置旁打开 **建筑工坊**。首次可保留「每次询问」，或在设置中分别选建造模式、复用策略、手动/自动评选、团队人数和返工上限。工坊不自动发消息；选用构件后可复制需求。
2. **新建会话 → 建筑生成**，描述建筑。每个项目第一题重新确认 Java 版本，再确认 X/Y/Z、风格、地形禁改区、内饰、园林和文件名。确认后开工，临时要求优先。原会话不自动换预设。
3. 节能只用主管；标准默认设计和验收分开；精品、大师可由不同设计师出草模，独立角色看同机位图融合，成品后再评审。自定义按设置规划。默认总人数上限 6，满配大师需设为 8 人、4 稿。上限含主管。多智能体消耗额外 Token，时间及 Token 预算为规划值。模型通过 DSH 原生工具派发，不是运行命令自动购买模型服务。
4. 交付保留完整版；`--no-split` 关闭自动分区，`--no-extract` 关闭本次提炼。经审查的原创局部可生成项目候选包，在工坊的同步页收集，点详情审核，确认后转入独立库；**转入不等于发布**。需要同步时再核对目标仓库并确认发布。

## 从零建自己的库

1. **库管理 → 新建本地库**，填一个名称，如「我的中式庭院」，点创建。无需 GitHub、无需指定文件夹。新建的是本机空库，不会自动生成建筑，也不会把现有库搬走。
2. 在新库上点 **添加构件**，会切换到可浏览的构件列表，并将「复制到哪个库」设为新库。选中喜欢的已验证或精选构件，点 **复制入库**。原件保留，「选用」则只影响建造清单。
3. 自己设计的构件也可以收录。把项目交付的候选包交给 **同步与备份 → 从建筑成品收集新构件**，点「查看待审核构件」，在详情里审核通过后复制入库。没有候选包时，不要在这里导入整库或投影。
4. **同步与备份 → 本地备份** 选择这个库，填写一个尚不存在的 ZIP 文件路径后导出。仅备份已审核构件与预览。换机时从 **库管理 → 导入已有构件库** 导入整库 ZIP 或目录。创建本地库不创建 GitHub 仓库，若要上传到已有的 GitHub 构件库，先复制到该库，再核对地址和发布范围。

设置页会按当前选择预估人数、稿数和分工。切换开关不会启动模型；保存后在新的「建筑生成」会话中使用。开工前仍需确认 Minecraft 版本和方案。

## 删除和找回单个构件

在 **构件库** 的构件卡片或详情点 **删除**，核对名称和所属库后点 **移入回收站**。只读库不显示删除按钮。构件和预览会从原目录移到本机工坊回收站，取消收藏和选用，AI 不再检索它；现有投影不受影响。按 Esc 或点取消可放弃操作。

误删时打开 **回收站 → 恢复**，可还原原件、预览、审核状态和收藏，但不会自动选用。原库须仍连接，且不会覆盖同编号构件。回收站不随库导出或上传。**本机删除不会立即更改 GitHub，但以后手动发布该库也会同步删除。**

## 构件库与换机

[子午建筑库](https://github.com/WHATAE86/mc-building-library) 1.1.0 现有 23 件、12 类。先升级工坊至 1.1.1 或更高，再更新数据。旧配方缺省保持原样；精修的参数化构件可传 `detailed=False` 切回基础造型。新增六座独立建筑是固定尺寸快照，可直接放置，入口均面向 −Z。它们不是完整城市，也不需要 AI 重新设计才能放入项目。

工坊自动发现和插件同级的 `mc-building-library`；其他电脑可在同步页下载 `https://github.com/WHATAE86/mc-building-library.git`，或在库管理中导入目录、ZIP。同编号库只保留一个挂载。断开不删文件。目录挂载直接修改该目录；ZIP 安装为副本，只有托管下载或已有 Git 工作副本才能同步。

![子午建筑库图鉴](tools/library_contact_sheet.png)

- 只解释受限数据配方，不运行库中代码。工坊设置、收藏、选用和个人候选默认在 `~/.dsh/mc-builder/studio`（可指定 `MC_STUDIO_HOME`），不随 Git 同步。发布仅包含已验证/精选数据、索引和预览；停用共享构件会影响下次发布清单。检查、拉取、历史和恢复均需 Git，私有库或写入需已有授权，不要粘贴令牌到地址。冲突时先另行备份，不强推。恢复只改本地，不重写远端历史。
- 需要 Python 3.10+、NumPy、Pillow；Windows 用 `python`，其他平台用 `python3`，可用 `MC_BUILDER_PYTHON` 指定解释器。自动识别仅处理边界清晰的小件；复杂构件需登记范围。无匹配参数配方时保存局部快照，不会自动反推出任意生成算法。
- 详见 [构件接口](skills/mc-structure-builder/references/components.md) 和 [团队分工](skills/mc-structure-builder/references/team.md)。`python studio_team.py demo --out 演示` 使用模拟角色测试比较、融合和真实验收，不冒充模型评审。大型项目用缩尺草模比较，成品独立按原尺寸实施，仍受可用内存影响。

## 建造与验收

- 从 `skills/mc-structure-builder/scripts` 运行 `python deliver.py --out 学院`（原创三栋学院，示范 DataVersion 4189），或 `python example_house.py --out 书屋`（两层与通透直梯，示范 5023）。Python ≥3.10，需 NumPy、Pillow；大模型建议安装 SciPy 加速连通性分析。
- 新项目用 `python scaffold.py 项目 --name 新建筑 --size 71,50,71 --data-version 4189`，参数仅示例，按已确认版本修改。填写 `build.py` 的 `build()`。用 `--draft` 仅出图，再运行不带此参数的命令验收。先看总览，必要时再看局部。
- 复用同一提示词与确认条件（`plan.brief`）时，可传 `--baseline 上次输出/审计报告.json --out 新目录`。只选自己认可的 0.8 报告，且不能覆盖基准。比较主建筑数、占地率、入口、目标点和高度层数，最长平墙不能增加。不是绝对美观度，仍需同机位看图。
- 0.8 不再靠模型给自己打分。最终文件经 `review_gate.py` 回读，复算登记范围的支承、通行、入口、几何和密度，核对预览摘要。`--legacy` 仅归档核对旧报告，不能当新版验收。主文件始终保留；大结构或 `--split` 另出编号分区和偏移清单。
- API 和能力边界见 [快速参考](skills/mc-structure-builder/references/quick.md)。仓库根目录：`python -B -m unittest discover -s tests`。

## 安装

在 DSH 中用插件管理安装本目录（`plugin_manager` 的 `install_bundle` 或 **Plugins → Add plugin** 选择本地目录）。安装后新建会话，在预设选择器中选择 **建筑生成**。现有会话保持原预设；请新建会话验证。

## 自测

```bash
python skills/mc-structure-builder/scripts/example_house.py --out 示例输出
python -B -m unittest discover -s tests
node --test tests/bridge.test.js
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
