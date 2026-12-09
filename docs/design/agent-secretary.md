# secretary（agent/secretary）

## 职责边界

秘书队列：把岗位/任务推入队列（push）、刷新/结束（flush/finish）、列出与丢弃（list/discard）、
队列状态机规格（status）、定时关联（timers）。不负责工单状态（tickets）、不负责会话回合（sessions）。

## 设计意图

秘书是**"谁该动了"的排序器**：任务不会自己排队，必须有一处显式决定优先级与出队时机。
队列状态机（`secretary.status` 只读下发）写成规格后，前端只按规格展示迁移，不再自己存一份状态表。

## 不变量

1. 入队幂等：同一任务重复 push 不产生两条；出队即 finish 或 discard，二者互斥。
2. 队列状态枚举与合法迁移只在规格里定义（`console.yaml`/状态机表），路由不写 if。
3. finish 之后不许再被 flush 出队。
4. discard 必须带原因（可审计：为什么没做）。
5. timers 关联只做引用，不在秘书里推进定时器。

## 状态机与时序

push → queued →（flush 出队）running → finish / discard。
时序要点：出队（flush）先行，执行结果决定 finish 还是 discard。

## 失败与恢复

- 执行方崩了：条目停在 running，由停滞扫描（tickets.stall_scan）点名并回收。
- 队列积压：status 里的计数是唯一口径，不靠日志统计。

## 边界：不该做什么

- 不要在秘书里改工单状态。
- 不要用"最近更新时间"判断任务死活（进展签名才是）。
- 不要把队列存进内存。

## 改动路径

1. `agent/secretary/__init__.py`：push/flush/finish/list/discard/status/timers。
2. `agent_common/demand_engine/data/console.yaml`：队列状态机规格。
3. 改完跑 `python3 scripts/run_tests.py --modules test_secretary` 与 `gate_screens`。
