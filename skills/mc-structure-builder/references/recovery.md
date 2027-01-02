# 额度故障、替补与断点续建｜主管操作卡

只在真实工具回执或 `list_agents` 状态表明失败时使用。不要把“已预留”“已返回调用参数”或“模型仍在授权目录”当成已经启动或仍有额度。不要读取、保存或转发密钥、令牌和供应商原始响应；`--reason` 只用于分类，状态文件只保存类别和简短标签。

## 先看断点

```text
python studio_recovery.py status --out D
```

报告按最新 `任务清单.json` 和 `派发进度.json` 核对：已交付、文件损坏、已停止、尚未返回、未交付。它不重做已交付岗位，不重置 `spent`、`reserved`、历史轮次或原成员身份。关闭 DSH 后再次执行仍可从同一项目继续。任务清单变化时拒绝覆盖，必须另建项目。

## 单个成员失败

先根据实际回执记录。`--stopped` 只能在工具明确拒绝、成员已失败或 `list_agents` 显示 inactive 时使用；仍在 running 或状态未知时用 `--not-stopped`，此时不能接管。

```text
python studio_recovery.py fail --out D --role builders-2 --kind exhausted --reason "额度不足" --stopped --agent-state failed
```

类别处理：

- `transient`、`rate_limit`、`interrupted`：最多两次退避重试。`retry` 已知真实会话时复用原成员，不换模型；退避未结束不得提前重试。
- `exhausted`：停止重试，也不能沿用原模型。可在用户确认后用新身份补派；必须同时提供最新 `--models` 和有依据的 `--routing`，否则只能选择主管接管或暂停。
- `unavailable`、`permission`：不重试，也不能沿用原路由。只有提供方恢复、替代路由仍获授权且用户确认时才可补派，否则暂停或由主管接管允许的岗位。
- `invalid`：先把损坏文件隔离，保留原件，再补派缺失部分。
- `unknown`：暂停，直到能确认停止状态。

补派先预览，再确认；确认摘要变化、预算不足、路由未授权或已有接管记录都会拒绝：

```text
python studio_recovery.py takeover --out D --role builders-2 --kind subagent --models M.json --routing R.json
python studio_recovery.py takeover --out D --role builders-2 --kind subagent --models M.json --routing R.json --confirmed --expect 预览digest
```

替补沿用原岗位、独占文件、区域和设计规范，只补缺失部分；新身份不会冒充原成员。已交付文件保持原样。预算按当前 `max(spent,reserved)` 再检查，不因接管清零。

每次确认接管都会按阶段预留 Token，并记在该岗位名下；同一份余额不能被多次接管重复使用。接管再次失败时只释放该岗位尚未消耗的预留。已锁定的岗位模型不能通过替代路由覆盖。融合阶段的替补使用该融合阶段自己的在途记录，不进入普通施工等待队列。

## 主管接管

规划、设计和施工可以在用户明确同意后由主管接管；融合与独立验收不能由主管冒充。主管完成实际文件后登记：

```text
python studio_recovery.py takeover --out D --role builders --kind lead
python studio_recovery.py takeover --out D --role builders --kind lead --confirmed --expect 预览digest
python studio_run.py next --out D --limit 实时上限 --running 正在运行总数 --compact
python studio_recovery.py complete-lead --out D --role builders
```

`next` 返回 `lead_resume` 时，主管只完成该岗位缺失部分。独立意见缺失时最终验收必须暂停，不能把主管复核写成独立通过。

## 所有子智能体不可用

`studio_run.py next --no-delegation` 只返回断点和 `lead_takeover/pause`，不写进度、不改权限。确认提供方确实不可用后：

```text
python studio_recovery.py unavailable --out D --reason "子智能体提供方不可用" --agent-state unavailable
python studio_recovery.py lead-all --out D
python studio_recovery.py lead-all --out D --confirmed --expect 预览digest
```

批量接管只包含尚未派发且未交付的规划、设计和施工岗位；已派成员继续等待真实回执，融合和独立验收保持暂停。接管后按 `next` 的 `lead_resume` 逐项完成并登记。

委派能力恢复后，下一次正常 `studio_run.py next` 会自动解除整体不可用记录，逐席故障和已批准接管继续保留。也可显式执行 `python studio_recovery.py recovered --out D`。解除不会清除单席失败、预算预留或历史记录。

## 损坏文件

```text
python studio_recovery.py quarantine --out D --role builders
```

隔离前必须先用 `fail` 记录原任务已停止及宿主状态；仍在运行或状态未知时不能隔离。原件移到 `D/恢复隔离/`，不删除。隔离后该岗位按缺失处理；有效成果不能隔离。

## 恢复后的继续

额度恢复后先 `status`，再执行原 `studio_run.py next`。不要重新规划、覆盖 `任务清单.json`、清空历史或重做已交付岗位。若需要换模型或增加预算，先说明影响并取得用户同意；所有新成员仍须使用 DSH 原生 `subagent`，复用只用真实会话的 `send_message`。
