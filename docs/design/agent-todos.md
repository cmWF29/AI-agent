# todos（agent/todos）

## 职责边界

待办的写入与上下文读取：`todos.apply`（增删改，走效果清单落盘）、`todos.context`（给上下文用的
摘要）。不负责工单（tickets）、不负责提醒调度（timer）。

## 设计意图

待办是**上下文的一部分**：Agent 每轮需要知道自己欠了什么，所以读取要窄（只要摘要，不要全量
历史）。写入走 effect，是为了让"改待办"和"写消息"在同一串效果里要么都成、要么都不发生。

## 不变量

1. 写入只经 `todos.apply` → `runtime.apply` effect，不直接落盘。
2. `todos.context` 只返回未完成项与最近完成项（有上限），不返回全量。
3. 条目 id 稳定（重排不改 id），否则上下文里的引用会失效。
4. 完成即从"未完成"视图移除，但保留历史供审计。

## 状态机与时序

新增 → 未完成 →（完成 | 取消）→ 历史。
时序：apply 的效果串里先写条目再结算（与 runtime 同一口径）。

## 失败与恢复

- 写入失败：apply 停在此条，重放可重试；因为没有结算，不算完成。
- 上下文读取失败：返回空并可重试，不让回合因此崩溃。

## 边界：不该做什么

- 不要在 todos 里做优先级算法（排序属于秘书/视图）。
- 不要把待办当作工单状态存储。

## 改动路径

1. `agent/todos/__init__.py`：apply/context 两个路由。
2. `agent/todos/private/`：条目结构与摘要纯函数。
3. 改完跑 `python3 scripts/run_tests.py --modules test_todos`。
