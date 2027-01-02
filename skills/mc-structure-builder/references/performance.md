# 主管速查｜模型、并发与选稿

`D` 为本项目专属目录。以下操作由主管完成，用户不写 JSON 或命令。不要读取旧项目、其他会话或浏览器配置来猜授权。所有模式仍按 team.md 分开确认建筑和分工。

## 模型与用量

1. 所有多人模式先读 `mc_studio(action='defaults')`，把 `mc_studio(action='models')` 的原始结果写入项目专用 M.json。只可信任精确的 provider/model 对，不复制凭据。固定团队 `studio_team.py plan` 和智能/自定义 `studio_manager.py propose` 都传 `--models M.json`。手动固定人数不代表固定模型。
2. `modelPolicy=default` 不指定路由，不动已保存的偏好。`manual` 优先用 `seatModels` 的一基席号，然后是 `roleModels`，其余跟随 DSH。`auto/quality/speed/economy` 且 `management.autoModels=true` 时，按本次任务选择：智能兼顾难度与成本，质量看相关设计与视觉能力，速度看真实同类响应，费用看同提供方明确倍率。锁定项、用户指定席位不可覆盖。不依据名称猜能力，不把倍率当最终账单，没有可靠依据则说明并保留默认或请用户指定。
3. 自动策略有依据时，另加 `--routing R.json`，提案与确认用同一文件，人数提案不再另填模型。格式示例（替换为真实授权标识）：`{"reason":"用户指定第二位设计师采用另一条路线做对照","roleModels":{"designers":{"provider":"p","model":"a"}},"seatModels":{"designers":{"2":{"provider":"p","model":"b"}}}}`。未授权、目录变化或冲突先停；无建议时不传 routing。费用优先仅在同提供方、全部标注明确倍率且最低唯一时可自动补空位。展示 `roster` 实际结果和选择依据。锁定后不得通过消息更换已启动者的模型。
4. 每次派发显式模型前更新 M.json，运行 `studio_run.py next` 时带 `--models M.json --compact`。短指令指向项目内各席独立简报；传原始 args，不复述全项目或大段日志。调用失败须如实报告，不能把计划当作已经启动。旧会话不强行套用新策略。

## 施工并发与计时

`parallelMode` 的 save/balanced/fast 分别是 4/8/16 名助手；host 使用可用宿主容量，custom 使用含主管的 `maxAgents`。计划上限受项目规模限制，实际每次取批还扣除宿主占用。不能为提速自行抬高并发、人数、Token 限额或增加付费模型。

- `scheduling=dependencies` 只在施工阶段滚动补位。须在分工确认前写好总体规划中的先后关系：`"buildDependencies":{"roofers":["builders"]}` 表示主体完工才能做屋顶。键值都用实际施工 role。共区默认互斥；确实无依赖且所有共区都能独立写入时可声明 `"buildWriteY":{"hall":{"builders":[0,39],"roofers":[40,51]}}`，为绝对闭区间；不能超出授权区域和限高。同岗竞选允许并行，装配仍只收胜者。不要用假高度把相互依赖的工作拆开。`batch` 维持整批等待，未登记依赖不会自动猜测施工顺序。
- 收到成员完成通知后再复查容量与取批，不轮询。阶段变化简报 `timing` 中的已完成、在途、待派、实测墙钟和手选等待，单位秒；耗时含交接，非模型 CPU 时间。`python studio_clock.py status --out D` 只读当前记录。仅当用户允许并指定可比项目，才加 `--allow-history --history D1 D2 D3`，至少三份同阶段、同规模、同配置、已通过且证据独立的完整计时才给 ETA。样本不足或 `etaSeconds=null` 明说无法可靠估计。未验收的历史工程不能充当已完成样本。

## 设计稿不是成品

`draftQuality` 为每份草稿非空气格上限：quick 15000、standard 50000、fine 100000、high 200000。大项目用缩尺、外壳和功能标记，四稿必须有实质差别。若缩尺，在确认的总图标注 `draftOnly:true`，实际施工用全尺寸，不叠草模。预览先展示对比图、各稿优点和代价。用户选稿或无多数时，`ask_user_question` 提供选稿、全部重做、局部重做、深化或融合、追加、放大、历史回退、暂停；可分层展示，禁止只让用户在现有稿中硬选。手选确认后仍按 `team.md` 完成独立评选和 `fuse --select`。

当前轮全部设计收齐并经 `next` 生成预览后，施工前可用以下命令（ROLE 换成实际角色，第一席通常是 designers，不是 designers-1）：

```text
python studio_rounds.py history --out D
python studio_rounds.py preview --out D --role designers-2 --round 1
python studio_rounds.py redo --out D --all --quality quick --note 改变整体布局
python studio_rounds.py redo --out D --role designers-2 --quality standard
python studio_rounds.py add --out D --role designers --note 增加围院方案
python studio_rounds.py refine --out D --role designers --source 1:designers=岛屿轮廓 --source designers-2=屋顶 --quality fine
python studio_rounds.py restore --out D --round 1
```

`preview` 不给轮号时看当前稿；展示单稿大图与俯视图。`add` 用原席位另出新稿，旧稿留在历史，不新增席位或同时叠加全部版本。`refine` 可取多稿优点重设计，禁止直接合并相互冲突的坐标。`restore` 可带多个 `--role` 仅恢复指定稿。变更先不带确认参数展示耗费、涉及席位与重评范围；用户明确同意后同命令加 `--confirmed --expect 返回的digest`。接着走原 `next`，复用原成员；旧融合意见失效。预算不清零。施工或验收已开始后不可覆盖旧工程换稿，须另开项目并获用户同意。
