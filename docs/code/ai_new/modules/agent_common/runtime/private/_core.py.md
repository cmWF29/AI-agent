---
source: ai_new/modules/agent_common/runtime/private/_core.py
hash: fe6da2f054e0d784d4c090e87e94c0c10e4c4838e94179e55101ae775e2189ea
symbols:
- __init__
- _workers
- workers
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
- orphan_keys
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
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-runtime.md

## 概览

运行设施实现：效果执行 + 后台调度（有界池复用）。

## 符号

### `__init__`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:36`

### `_workers`（method）— 源码第 62 行
- 职责: 显式 worker 数（启动参数 --workers）优先；非正整数一律忽略，退回配置。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:62`

### `workers`（method）— 源码第 77 行
- 职责: 进程分工的可观测面：启动横幅与健康探针共用同一份口径。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:77`

### `start_hook_poller`（method）— 源码第 82 行
- 职责: 常驻轮询 defer 队列：异步会话收尾晚于 HTTP 响应，收尾那一刻没人再 drain。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:82`

### `stop_hook_poller`（method）— 源码第 97 行
- 职责: 停轮询线程并等它退出；测试与进程收尾用，幂等。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:97`

### `hooks_health`（method）— 源码第 105 行
- 职责: 钩子闭环可观测：轮询线程是否活着、积压多少、失败留痕。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:105`

### `_hook_poll_seconds`（method）— 源码第 115 行
- 职责: 轮询间隔：配置唯一来源，至少 1 秒，避免空转打满 CPU。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:115`

### `_hook_poll_loop`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:119`

### `_poll_hooks_once`（method）— 源码第 123 行
- 职责: 跑一批待派发事件；没有 hooks 或队列空就跳过，不把轮询变成写盘。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:123`

### `_queue_path`（method）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:157`

### `_restore_hooks`（method）— 源码第 162 行
- 职责: 启动期把盘上残留的待派发事件回填内存；读不到按空队列收口。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:162`

### `enqueue_hook`（method）— 源码第 178 行
- 职责: 登记一条待派发 defer 事件：入内存并落盘，进程重启后不丢。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:178`

### `claim_hooks`（method）— 源码第 193 行
- 职责: 认领一批待派发事件：只打 in-flight 标记，不摘除。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:193`

### `ack_hooks`（method）— 源码第 211 行
- 职责: 派发成功：按 seq 摘除。只摘自己认领过的，不误删新入队的同 hook 事件。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:211`

### `nack_hooks`（method）— 源码第 220 行
- 职责: 派发失败：清 in-flight 放回队尾，attempts+1；到上限才丢弃并留痕。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:220`

### `pending_hooks`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:242`

### `clear_hooks`（method）— 源码第 246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:246`

### `_persist_hooks_locked`（method）— 源码第 251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:251`

### `_cfg_int`（method）— 源码第 260 行
- 职责: 运行期阈值一律先问配置：唯一来源在 config，缺配置才用构建默认兜底。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:260`

### `cancelled`（method）— 源码第 275 行
- 职责: 同一把钥匙上，since 之后有没有人置过打断位。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:275`

### `stop`（method）— 源码第 279 行
- 职责: 置打断位并等同一把钥匙上的后台任务收尾；不在跑就直接返回。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:279`

### `orphan_keys`（method）— 源码第 310 行
- 职责: 还在途但已被判超时的钥匙；自愈与验收用它确认"没被当成收尾"。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:310`

### `_await_future`（method）— 源码第 315 行
- 职责: 等后台任务收尾；返回是否真的收尾（超时/异常都算未收尾，必须让调用方知道）。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:315`

### `active_keys`（method）— 源码第 333 行
- 职责: 当前仍在跑的后台任务钥匙集合；供自愈扫描区分僵死记录与在途任务。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:333`

### `stream_put`（method）— 源码第 340 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:340`

### `stream_get`（method）— 源码第 352 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:352`

### `stream_clear`（method）— 源码第 361 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:361`

### `stream_subscribe`（method）— 源码第 370 行
- 职责: 登记一个等待事件；返回 Event，槽变化时被唤醒等待方。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:370`

### `stream_unsubscribe`（method）— 源码第 379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:379`

### `stream_events`（method）— 源码第 387 行
- 职责: 阻塞等待草稿槽变化：先对齐当前快照，无变化再阻塞等事件；醒后回最新快照。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:387`

### `_now`（method）— 源码第 406 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:406`

### `call`（method）— 源码第 409 行
- 职责: 同步跑一条需求并拿结果：在当前线程同步轨执行，不回投事件循环等待。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:409`

### `acall`（method）— 源码第 419 行
- 职责: 异步轨跑一条需求并拿结果：协程内 await，结果收口到能力面。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:419`

### `apply`（method）— 源码第 424 行
- 职责: 照单执行：单个 effect、或一串 effect，空则什么都不做。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:424`

### `_one`（method）— 源码第 459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:459`

### `dispatch`（method）— 源码第 481 行
- 职责: 后台跑一轮。已在跑就置打断位，等它自己收尾（已产出的会落盘），再开新一轮。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:481`

### `_work`（method）— 源码第 512 行
- 职责: 池线程内跑一棒：先等上一棒真正收尾，再判接管作废，最后跑需求；收尾自清。
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:512`

### `_run_demand`（method）— 源码第 550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/runtime/private/_core.py:550`
