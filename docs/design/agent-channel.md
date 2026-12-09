# channel（agent/channel）

## 职责边界

消息通道：入站消息收口、序列化落盘、按游标增量推送（SSE），以及"这条消息算不算处理完"的结算。
不负责解释消息内容（那是需求）、不负责模型回合（react）。

## 设计意图

把"入站"与"结算"分开：入站只负责把事实写下来（谁在什么时候发了什么），结算才表示"处理完成"。
两者混在一起就会出现"消息写进去了但没人处理也算完成"的假完成。曾经的丢消息事故正是因为
结算写在正文之前：apply 失败后同一 key 重放被判 reused。因此结算现在是 effect 串的末条。

## 不变量

1. **结算在效果串末条**，且与正文落盘同一串（由 runtime 的 atomic 保证）。
2. **游标严格递增**：SSE 订阅按游标增量取，同毫秒两次写入也必须换游标，否则漏推。
3. 非数字的 `tail/since` 一律 400（`bad_limit`/`bad_cursor`），不猜测、不截断成 0。
4. 单条消息上限与入站请求上限都在配置里显式声明（`server.max_connections` 等）。
5. 结算幂等：同一 key 重复结算不重复计。

## 状态机与时序

收到 → 追加正文 → 派发（驱动需求/岗位）→ 处理完成 → 结算 → 游标推进。
时序要点：append 先于 settle；游标只在 settle 成功后推进。

## 失败与恢复

- 派发失败：消息保留在通道，游标不前进，订阅方会再次看到（至多一次重复，不会丢）。
- 结算失败：`runtime.apply` 停在此条，重放可重新执行；因为没结算，不算完成。
- 排查：`agent/channel/private/_pure.py::_int_field`（游标解析）与 `channel/__init__.py`（settle 位置）。

## 边界：不该做什么

- 不要把 settle 挪到"派发成功之后、落盘之前"——顺序错一位就是丢消息。
- 不要在 SSE 路由里做业务过滤（过滤是视图的事）。
- 不要用时间戳当游标（同毫秒撞车）。

## 改动路径

1. `agent/channel/__init__.py`：入站、派发、settle 的拼接处。
2. `agent/channel/private/_pure.py`：`_int_field` 等纯函数（改这里不动路由）。
3. 改完跑 `python3 scripts/run_tests.py --modules test_channel` 与 `test_core`（结算顺序断言）。
