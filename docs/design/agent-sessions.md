# sessions（agent/sessions）

## 职责边界

会话档案的生命周期：建档、追加消息、归档、重启后自动续跑、把会话产物（trace/用量）收口。
不负责回合控制（react）、不负责模型调用（llm）、不负责工单状态（tickets）。

## 设计意图

会话是"跨回合的唯一持久事实"。把续跑放在 sessions 而不是 react，是因为重启是进程级事件，
只有 sessions 知道"哪些会话还没跑完"；react 只在活着的回合里存在。

会话档案按项目/工单归属归档，是为了让删除项目时能连带清理（knowledge/artifacts purge 依赖这个归属）。

## 不变量

1. **一条会话只有一个活跃 runner**：靠 store 幂等 claim 保证，重复启动会拿到"已在跑"。
2. **重启恢复是自动的**：未完成会话全部自动续跑，不需要人工点按钮（本项目的验收项）。
3. 归档只搬不改：归档写入走 `store.archive`，不改原记录内容（只改状态位与位置）。
4. 会话到工单的绑定在复用会话时必须同步（历史 bug：复用会话后项目绑定还是旧的）。
5. 产物（trace/用量）与会话一一对应，孤儿产物由清扫处理。

## 状态机与时序

active →（回合结束）→ idle/等待输入 →（归档）→ archived；异常态 blocked/cancelled 由 tickets 的
冻结与失败账本触发。时序要点：先落会话消息，再结算回合，最后更新会话状态。

## 失败与恢复

- 崩溃：未完成会话在重启后按 last_state 续跑；续跑要带"上次到哪"的锚点，否则重复执行。
- 归档失败：如实返回失败，不把状态改成 archived（状态必须跟着事实走）。
- 排查：`agent/sessions/private/_run_pure.py::finish`（第 426 行起，也是 144 行/31 分支的超级函数候选）。

## 边界：不该做什么

- 不要在会话里存"模型上下文全文"——上下文由 react 拼装，会话只存可审计的消息事实。
- 不要用会话 id 做业务主键（工单/项目才是主键）。
- 不要在续跑时重放全部回合：只续未完成的那个回合。

## 改动路径

1. `agent/sessions/__init__.py`：路由与生命周期入口。
2. `agent/sessions/private/_run_pure.py::finish`：收口逻辑（改这里先读失败与归档两段）。
3. 改完跑 `python3 scripts/run_tests.py --modules test_sessions`；重启恢复场景用 e2e 的 restart 用例验证。
