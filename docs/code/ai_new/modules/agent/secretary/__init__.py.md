---
source: ai_new/modules/agent/secretary/__init__.py
hash: 3ecfc7b6375fd3685f183646b62f200d83c82fc7b9b779fbb3af895ca246061b
symbols:
- _flush_lock
- _serialized
- setup
- _session_caller
- _timer_tool
- _register_timer_tools
- _msg_tpl
- _cfg_secretary_paths
- _cfg_project_paths
- _path_for
- _project_state
- _read_state
- _write_effect
- _err
- _guard_project
- _route_push
- _assemble_goal
- _route_flush
- _route_finish
- _route_list
- _route_timers
- _route_discard
- _route_status
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-secretary.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目秘书模块：项目级自然语言路由与消息队列。

## 符号

### `_flush_lock`（function）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:25`

### `_serialized`（function）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:30`

### `setup`（function）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:39`

### `_session_caller`（function）— 源码第 65 行
- 职责: 会话上下文 → 权限调用方。工单内岗位走 ticket 作用域；秘书/PM 走 project 作用域。
- 位置: `ai_new/modules/agent/secretary/__init__.py:65`

### `_timer_tool`（function）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:78`

### `_register_timer_tools`（function）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:88`

### `_msg_tpl`（function）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:124`

### `_cfg_secretary_paths`（function）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:133`

### `_cfg_project_paths`（function）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:138`

### `_path_for`（function）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:143`

### `_project_state`（function）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:148`

### `_read_state`（function）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:167`

### `_write_effect`（function）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:179`

### `_err`（function）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:184`

### `_guard_project`（function）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:188`

### `_route_push`（function）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:201`

### `_assemble_goal`（function）— 源码第 233 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:233`

### `_route_flush`（function）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:249`

### `_route_finish`（function）— 源码第 314 行
- 职责: 批次收口：建单成功则 merged 回填，失败则回 pending 并记 last_error。
- 位置: `ai_new/modules/agent/secretary/__init__.py:314`

### `_route_list`（function）— 源码第 363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:363`

### `_route_timers`（function）— 源码第 405 行
- 职责: 本项目定时器只读代理：project 作用域隔离，转调 timer.list；越权/未就位不静默。
- 位置: `ai_new/modules/agent/secretary/__init__.py:405`

### `_route_discard`（function）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:422`

### `_route_status`（function）— 源码第 441 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/__init__.py:441`
