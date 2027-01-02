# @local/dsh-mc-builder

「建筑生成」是 DSH 的独立 Minecraft Java 投影设计预设。每次确认版本、尺寸、布局和留白，再用 Python 生成 `.litematic`。提供可复用的弧厅、宽拱、双开门、楼梯和屋顶。设计师决定风格与空间，脚本负责校验、预览和分区。

## 0.8 工作流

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
