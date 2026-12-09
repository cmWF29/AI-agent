---
source: ai_new/modules/agent_test/private/test_runtime_core.py
hash: ce89dc5a7bbeb46a830cadd40add62a5b7243f2e36b75cb8939880cfff2f284d
symbols:
- __init__
- done
- cancel
- result
- __init__
- call
- run_callable
- arun_callable
- __init__
- setUp
- test_restore_and_cfg
- test_hook_queue
- test_stop_and_cancel
- test_stream
- test_apply
- test_stream_cursor_is_strictly_increasing
- test_apply_atomic_stops_before_settle
- test_one
- test_call
- test_dispatch
- test_work
- test_stop_timeout_marks_orphan_instead_of_pretending_settled
- test_dispatch_busy_on_concurrent_same_key
- test_work_gives_up_when_prev_never_settles
- _loop
- test_hook_poller
- test_hook_poller_thread
- test_start
generated: gen_docs.py v1
updated_at: '2026-11-26T00:04:27'
---

# test_runtime_core.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

运行设施：defer 队列持久化、打断位、草稿槽订阅、effect 照单执行、后台接管。

## 符号

### `__init__`（method）— 源码第 17 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:17`

### `done`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:23`

### `cancel`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:26`

### `result`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:29`

### `__init__`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:37`

### `call`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:41`

### `run_callable`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:53`

### `arun_callable`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:56`

### `__init__`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:61`

### `setUp`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:68`

### `test_restore_and_cfg`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:73`

### `test_hook_queue`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:84`

### `test_stop_and_cancel`（method）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:110`

### `test_stream`（method）— 源码第 129 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:129`

### `test_apply`（method）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:159`

### `test_stream_cursor_is_strictly_increasing`（method）— 源码第 177 行
- 职责: 同一毫秒两次写入：游标不同，按旧游标不会漏掉新事件（R-13）。
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:177`

### `test_apply_atomic_stops_before_settle`（method）— 源码第 189 行
- 职责: 原子串：正文写失败就停，settle 不得执行（否则台账 done、正文丢失）。
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:189`

### `test_one`（method）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:206`

### `test_call`（method）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:215`

### `test_dispatch`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:220`

### `test_work`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:231`

### `test_stop_timeout_marks_orphan_instead_of_pretending_settled`（method）— 源码第 254 行
- 职责: stop 超时不能当成已收尾：在途任务随后照旧落盘，会把删掉的会话写回来。
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:254`

### `test_dispatch_busy_on_concurrent_same_key`（method）— 源码第 264 行
- 职责: 同一把钥匙正在占坑时并发第二次 dispatch：回 busy，不排第三棒进池。
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:264`

### `test_work_gives_up_when_prev_never_settles`（method）— 源码第 269 行
- 职责: 上一棒界内没退出就放弃本棒，不并发硬闯；放弃必须留痕。
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:269`

### `_loop`（method）— 源码第 279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:279`

### `test_hook_poller`（method）— 源码第 288 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:288`

### `test_hook_poller_thread`（method）— 源码第 328 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:328`

### `test_start`（method）— 源码第 349 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_runtime_core.py:349`
