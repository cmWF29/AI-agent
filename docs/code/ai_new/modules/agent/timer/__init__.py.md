---
source: ai_new/modules/agent/timer/__init__.py
hash: 2763c398449fa963e8fefdeb8c48d0a31c4441b254c7ec6b3298a8d8b3af8eff
symbols:
- setup
- start
- _cfg
- _msg
- _doc
- _record_path
- _runs_path
- _load_records
- _find
- _write_effect
- _json_line
- _audit_effect
- _audit
- _err
- _route_create
- _baseline
- _route_list
- _route_index
- _authorize_load
- _route_update
- _route_pause
- _route_resume
- _route_toggle
- _route_delete
- _route_tick
- _route_plan
- _route_record
- _route_budget
- _route_report
- _route_history
- _register_tools
- _tool_fn
- _session_caller
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-timer.md 尚未写，按 docs/design/README.md 模板补）

## 概览

定时器模块：项目→工单架构上的跨期调度。

## 符号

### `setup`（function）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:18`

### `start`（function）— 源码第 42 行
- 职责: 上线入口：拉起后台扫描循环；启动即按 next_at 与 max_catchup 补触发漏跑槽位。
- 位置: `ai_new/modules/agent/timer/__init__.py:42`

### `_cfg`（function）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:63`

### `_msg`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:68`

### `_doc`（function）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:73`

### `_record_path`（function）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:94`

### `_runs_path`（function）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:98`

### `_load_records`（function）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:102`

### `_find`（function）— 源码第 116 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:116`

### `_write_effect`（function）— 源码第 123 行
- 职责: 台账写入只交本批变化：存储层锁内按 id 合并，不交整档快照。
- 位置: `ai_new/modules/agent/timer/__init__.py:123`

### `_json_line`（function）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:135`

### `_audit_effect`（function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:140`

### `_audit`（function）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:145`

### `_err`（function）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:162`

### `_route_create`（function）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:168`

### `_baseline`（function）— 源码第 246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:246`

### `_route_list`（function）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:257`

### `_route_index`（function）— 源码第 267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:267`

### `_authorize_load`（function）— 源码第 278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:278`

### `_route_update`（function）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:291`

### `_route_pause`（function）— 源码第 317 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:317`

### `_route_resume`（function）— 源码第 329 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:329`

### `_route_toggle`（function）— 源码第 347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:347`

### `_route_delete`（function）— 源码第 356 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:356`

### `_route_tick`（function）— 源码第 369 行
- 职责: 扫描入口：只按名跑 timer-tick 需求，触发与状态收口都在需求树里显式写。
- 位置: `ai_new/modules/agent/timer/__init__.py:369`

### `_route_plan`（function）— 源码第 382 行
- 职责: 扫描规划：算出到期槽位并分成 notify/spawn 两路任务，不改状态、不触发。
- 位置: `ai_new/modules/agent/timer/__init__.py:382`

### `_route_record`（function）— 源码第 418 行
- 职责: 槽位收口：按一次触发的实际结果更新定时器状态并产出运行审计。
- 位置: `ai_new/modules/agent/timer/__init__.py:418`

### `_route_budget`（function）— 源码第 477 行
- 职责: 进展预算：触发后核对跟踪目标有没有动，连续无进展超阈值自动暂停并留痕。
- 位置: `ai_new/modules/agent/timer/__init__.py:477`

### `_route_report`（function）— 源码第 534 行
- 职责: 扫描汇总：把规划期跳过与逐槽位收口结果汇成对外 fired/skipped。
- 位置: `ai_new/modules/agent/timer/__init__.py:534`

### `_route_history`（function）— 源码第 547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:547`

### `_register_tools`（function）— 源码第 570 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:570`

### `_tool_fn`（function）— 源码第 604 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/__init__.py:604`

### `_session_caller`（function）— 源码第 614 行
- 职责: 会话上下文 → 权限调用方；作用域与项目/工单取会话记录，模型参数不可改写。
- 位置: `ai_new/modules/agent/timer/__init__.py:614`
