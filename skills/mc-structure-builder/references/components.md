# 参数化组件与独立构件库

`mcgen.components` 提供纯数据构件解释器。所有配方都是 JSON，绝不读取或执行仓库内代码；第三方只允许数据配方。
独立库 `mc-building-library/`（`meridian` / 子午建筑库）1.1.0 共 23 件、12 类。16 件参数化构件支持 `detailed=True` 精修样式，未指定时沿用基础样式，`detailed=False` 可显式切回。水庭及六座独立建筑为固定快照，不支持参数覆盖。请先升级插件到 1.1.1 再更新构件库。

新增建筑使用 `library.place(g,'meridian:buildings.chalet',(x,y,z))`。编号末尾可换为 `forge`、`conservatory`、`observatory`、`teahouse`、`theatre`。全部以 −Z 为正面，本地 Y=0 是地板；留足进深，不要把基座挤入已有道路或其他建筑，室内空气不会自动挖空山体。复用后重新检查实际场地动线。

## 项目使用

用 `mc_studio(action='search',query='楼梯',data_version=5023)` 或 `python studio.py search --category stairs --data-version 5023` 查已审核摘要，`python studio.py info meridian:stairs.open` 看配方。构件版本取实际目标，示例不代替确认。脚手架内 `library.place(g,'meridian:stairs.open',(10,4,10),steps=6)` 向 +Z 上坡；检查 `overwritten`，留平台、净空和通路。可用 `Library(版本,reuse='specified',selected=['库:构件'])` 固定本次策略；`plan['used_components']` 记录实际使用。未找到合适构件则原创，指定模式先征求同意。

只登记用户允许沉淀的原创局部：`plan['candidates']=[dict(id='study.light',name='灯下阅览席',category='furniture',box=[9,12,2,3,27,28],tags=['木作'])]`。可选 `recipe` 须与局部体素逐格一致，否则跳过；未提供时生成快照，不会推断任意程序。自动识别仅限隔离小件。若只收一个，在交付计划 JSON 上运行 `studio_extract.py --lite 主投影 --plan 计划 --out 成品目录 --id study.light`。成品报告内的 `plan` 需先单独取出。候选包不含项目路径与会话，审核构件名、标签和描述后再转入共享库。

## 公共 API

| 函数 | 说明 |
|---|---|
| `validate(component) -> None` | 校验 10 字段白名单、类型/范围、`recipe.kind` 与参数边界；不合法抛 `ValueError` |
| `build(component, **overrides) -> Grid` | 生成局部原点 `Grid`，已归一化为 `bbox.min == (0,0,0)`；`overrides` 同样受参数校验 |
| `place(g, component, position=(0,0,0), **overrides) -> dict` | 放入目标 `Grid`；越界时**不写入**并返回 `{"ok": False, "placed": 0, "message": "out_of_bounds"}`；成功返回 `ok/placed/overwritten/position/size/message` |
| `preview(component) -> bytes` | 等轴透视离线 PNG 字节（≤ 512 KiB，非游戏内截图） |
| `extract(g, box, *, id, name, category, data_version, tags=()) -> dict` | 从闭区间 `[x0,x1,y0,y1,z0,z1]` 提炼 `snapshot` 候选构件；局部原点、纯坐标+状态数据、无个人信息 |
| `dumps(component) -> bytes` | 稳定 UTF-8 JSON 字节（排序键、紧凑分隔），供索引 sha256 使用 |

## 组件字段（严格 10 键）

`id, name, version, category, tags, description, status, minDataVersion, maxDataVersion, recipe`

- `id`：`^[a-z][a-z0-9._-]{0,63}$` 且不含 `..`；库 `library.id` 同规则
- `version`：`^\d{1,3}\.\d{1,3}\.\d{1,3}$`
- `category`：`stairs, entrances, roofs, towers, windows, furniture, lighting, landscape, buildings, bridges, walls, decorations`
- `status`：`candidate / verified / featured / retired`（`extract` 产生 `candidate`；审核后发布）
- `tags`：≤ 12 条短字符串；`description`：≤ 400 字符，无控制字符
- `minDataVersion <= maxDataVersion`，均为 `[1,99999]`
- `recipe`：`{"kind": str, "params": dict}`，无额外键

## 参数化类型

参数均可省略（取默认值），整数/布尔/白名单枚举强校验。

| kind | 典型类别 | 参数（范围 / 默认） |
|---|---|---|
| `stairs` | stairs | `steps 2..14/8`, `width 2..8/3`, `tread 1..3/2`, `material`, `rail_material`, `rail=True`, `landing=True`, `stringer=True` |
| `arch_gate` | entrances | `width 3..11/5`, `height 4..12/7`, `depth 1..4/2`, `frame`, `accent`, `open=True`, `keystone=True` |
| `gable_roof` | roofs | `width 5..19/9`, `depth 5..19/9`, `pitch 1..4/2`, `eave 0..2/1`, `material`, `trim`, `dormer=True` |
| `watch_tower` | towers | `size 4..10/6`, `height 8..24/14`, `material`, `roof_material`, `balcony=True`, `windows=True`, `battlement=True` |
| `bay_window` | windows | `width 3..9/5`, `height 3..8/5`, `projection 1..4/2`, `frame`, `glass`, `mullions=True`, `sill=True` |
| `study_desk` | furniture | `width 3..8/5`, `depth 2..5/3`, `height 2..4/3`, `wood`, `accent`, `drawers 0..3/2`, `lamp=True` |
| `lantern_post` | lighting | `height 3..10/6`, `arm 0..3/2`, `post_material`, `lamp_material`, `double=False`, `base=True` |
| `courtyard_tree` | landscape | `height 4..12/8`, `spread 2..6/4`, `trunk`, `leaves`, `fruit=True`, `planter=True` |
| `pavilion` | buildings | `width 5..13/9`, `depth 5..13/9`, `height 4..10/6`, `material`, `roof_material`, `columns 4..8/4`, `open=True` |
| `footbridge` | bridges | `span 5..17/9`, `width 3..7/4`, `rise 1..4/2`, `material`, `rail_material`, `posts=True` |
| `buttress_wall` | walls | `length 4..16/10`, `height 3..10/6`, `thickness 1..3/2`, `material`, `trim`, `buttresses 0..4/3`, `crenellation=True` |
| `altar_screen` | decorations | `width 4..12/7`, `height 3..8/6`, `depth 1..2/1`, `material`, `inlay`, `pattern ∈ lattice/sunburst/wave` |

材质参数仅接受有已知预览色的方块白名单（石、木、金属、混凝土、玻璃、灯源、树叶）。

## snapshot 数据配方

`{"kind": "snapshot", "params": {"size": [sx,sy,sz], "palette": ["minecraft:air", ...], "blocks": [[x,y,z,palette_index], ...]}}`

- `palette` 最长 64 条，方块状态经安全正则与长度校验
- `blocks` 最长 4096 条，坐标在 `size` 内且不得重复，`palette_index` 非 0
- 适用于 `extract` 的候选沉淀与审核入库，不含个人信息或代码

## 安全上限

任意轴 `<= 64`，体积 `<= 131072`；快照最多 4096 个坐标记录、64 个状态。越界参数、未知参数、未知配方类型、非法方块状态一律抛 `ValueError`。生成后再次复核尺寸与体积。

## 库目录约定

```
mc-building-library/
  library.json            {"schema":1,"id":"meridian","name":"子午建筑库","version":"1.1.0"}
  catalog.json            {"schema":1,"items":[{"id":"stairs.open","sha256":"..."}]}
  components/<id>.json    // UTF-8 组件 JSON 原始字节，sha256 对应此文件
  previews/<id>.png       // 可选，<= 512 KiB
  README.md, LICENSE, tools/
```
