# @local/dsh-mc-builder

「建筑生成」Agent 预设 bundle：为 DSH 增加一个独立的 `mc-builder` 模式，内置 `mc-structure-builder` 技能与 `mcgen` 工具库，用于用代码生成 Minecraft `.litematic` 结构文件。适用于各种建筑类型与风格，不预设某一种建筑。

## 内容

- `cordis.patch.yml`：插入预设行 `preset-mc-builder`（`config.id: mc-builder`，名称「建筑生成」，order 7）。人格要求：开场先 `ask_user_question` 问清风格/X-Y-Z 尺寸/原创或复刻/内饰/文件名，设计确认单经用户确认后才生成；交付必须通过格式校验、结构审计、预览自查与 `review_gate` 闸门；产物默认中文文件名。预设内的 `skill-filesystem` 通过 `bundledSkillDir` 只挂载本包自带的技能。
- `skills/mc-structure-builder/`：技能正文、参考文档（风格目录、通用设计指南、布达拉宫案例复盘、格式、验收清单、mcgen API）、`mcgen` 库与脚本（`review_gate.py`、`validate_litematic.py`、`example_house.py`、`scaffold.py`）。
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
- `bundledSkillDir` 优先按 bundle 自身补丁的 `baseUrl` 定位 `skills/`，其次 `$DSH_PROFILE_DIR/node_modules/@local/dsh-mc-builder/skills`，最后 `~/.dsh/profiles/<profile>/node_modules/...`。

## 许可证

Copyright (C) 2026 WHATAE86

本项目采用 **GNU General Public License v3.0（GPL-3.0-only）** 授权，完整条款见 [LICENSE](LICENSE)。您可以在许可证条款下自由使用、修改和再分发本项目；分发修改版本时须同样以 GPL-3.0 开源并提供对应源码。
