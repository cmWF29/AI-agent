---
source: ai_new/modules/agent_common/runtime/private/_core.py
hash: 45ca755cc8e265592dad54fea52bfe711360d51d43302a16e8c7ba74f3c85d40
symbols:
- __init__
- start_hook_poller
- stop_hook_poller
- hooks_health
- _hook_poll_seconds
- _hook_poll_loop
- _poll_hooks_once
- _queue_path
- _restore_hooks
- enqueue_hook
- claim_hooks
- ack_hooks
- nack_hooks
- pending_hooks
- clear_hooks
- _persist_hooks_locked
- _cfg_int
- cancelled
- stop
- _await_future
- active_keys
- stream_put
- stream_get
- stream_clear
- stream_subscribe
- stream_unsubscribe
- stream_events
- _now
- call
- acall
- apply
- _one
- dispatch
- _work
- _run_demand
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _core.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

运行设施实现：效果执行 + 后台调度（有界池复用）。

## 符号

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `start_hook_poller`（method）
- 职责: 常驻轮询 defer 队列：异步会话收尾晚于 HTTP 响应，收尾那一刻没人再 drain。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stop_hook_poller`（method）
- 职责: 停轮询线程并等它退出；测试与进程收尾用，幂等。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `hooks_health`（method）
- 职责: 钩子闭环可观测：轮询线程是否活着、积压多少、失败留痕。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_hook_poll_seconds`（method）
- 职责: 轮询间隔：配置唯一来源，至少 1 秒，避免空转打满 CPU。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_hook_poll_loop`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_poll_hooks_once`（method）
- 职责: 跑一批待派发事件；没有 hooks 或队列空就跳过，不把轮询变成写盘。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_queue_path`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_restore_hooks`（method）
- 职责: 启动期把盘上残留的待派发事件回填内存；读不到按空队列收口。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `enqueue_hook`（method）
- 职责: 登记一条待派发 defer 事件：入内存并落盘，进程重启后不丢。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `claim_hooks`（method）
- 职责: 认领一批待派发事件：只打 in-flight 标记，不摘除。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `ack_hooks`（method）
- 职责: 派发成功：按 seq 摘除。只摘自己认领过的，不误删新入队的同 hook 事件。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `nack_hooks`（method）
- 职责: 派发失败：清 in-flight 放回队尾，attempts+1；到上限才丢弃并留痕。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `pending_hooks`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `clear_hooks`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_persist_hooks_locked`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_cfg_int`（method）
- 职责: 运行期阈值一律先问配置：唯一来源在 config，缺配置才用构建默认兜底。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `cancelled`（method）
- 职责: 同一把钥匙上，since 之后有没有人置过打断位。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stop`（method）
- 职责: 置打断位并等同一把钥匙上的后台任务收尾；不在跑就直接返回。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_await_future`（method）
- 职责: 等后台任务收尾；等待失败不掀翻删除链路。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `active_keys`（method）
- 职责: 当前仍在跑的后台任务钥匙集合；供自愈扫描区分僵死记录与在途任务。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_put`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_get`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_clear`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_subscribe`（method）
- 职责: 登记一个等待事件；返回 Event，槽变化时被唤醒等待方。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_unsubscribe`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_events`（method）
- 职责: 阻塞等待草稿槽变化：先对齐当前快照，无变化再阻塞等事件；醒后回最新快照。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_now`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `call`（method）
- 职责: 同步跑一条需求并拿结果：在当前线程同步轨执行，不回投事件循环等待。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `acall`（method）
- 职责: 异步轨跑一条需求并拿结果：协程内 await，结果收口到能力面。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `apply`（method）
- 职责: 照单执行：单个 effect、或一串 effect，空则什么都不做。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_one`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `dispatch`（method）
- 职责: 后台跑一轮。已在跑就置打断位，等它自己收尾（已产出的会落盘），再开新一轮。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_work`（method）
- 职责: 池线程内跑一棒：先等上一棒真正收尾，再判接管作废，最后跑需求；收尾自清。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_run_demand`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
