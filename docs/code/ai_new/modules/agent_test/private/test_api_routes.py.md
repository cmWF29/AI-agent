---
source: ai_new/modules/agent_test/private/test_api_routes.py
hash: 1b307ef2e5536baeb8a47434cc8fe649c942a4cffa786f1442a100d60822851a
symbols:
- __init__
- bindings
- describe
- reload
- __init__
- register
- call
- notify
- routes
- contract
- _load_contracts
- __init__
- start
- stop
- setUp
- test_setup_assigns_api_and_registers_routes
- test_open_listen_skips_when_no_kinds
- test_open_listen_starts_server_and_registers_stop
- test_restart_listen_stops_previous_server
- test_start_marks_started
- test_snapshot_and_compile_route
- test_compile_transport_reloads_and_restarts_listen
- test_compile_transport_skips_when_api_missing
- test_restart_listen_without_previous_server
- test_compile_transport_without_started_skips_restart
- test_module_level_wrappers
- _modules
- _internal
- test_internal_routes_explain_why_not_remote
- test_internal_routes_absent_from_platform_table
generated: gen_docs.py v1
updated_at: '2026-11-26T09:13:29'
---

# test_api_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 模块装配面：监听起停、拓扑重编、快照与注册/调用/契约包装。

## 符号

### `__init__`（method）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:14`

### `bindings`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:18`

### `describe`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:21`

### `reload`（method）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:24`

### `__init__`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:29`

### `register`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:36`

### `call`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:40`

### `notify`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:44`

### `routes`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:48`

### `contract`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:51`

### `_load_contracts`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:54`

### `__init__`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:59`

### `start`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:64`

### `stop`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:68`

### `setUp`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:73`

### `test_setup_assigns_api_and_registers_routes`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:83`

### `test_open_listen_skips_when_no_kinds`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:90`

### `test_open_listen_starts_server_and_registers_stop`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:94`

### `test_restart_listen_stops_previous_server`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:103`

### `test_start_marks_started`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:111`

### `test_snapshot_and_compile_route`（method）— 源码第 116 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:116`

### `test_compile_transport_reloads_and_restarts_listen`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:124`

### `test_compile_transport_skips_when_api_missing`（method）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:132`

### `test_restart_listen_without_previous_server`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:138`

### `test_compile_transport_without_started_skips_restart`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:143`

### `test_module_level_wrappers`（method）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:151`

### `_modules`（method）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:172`

### `_internal`（method）— 源码第 176 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:176`

### `test_internal_routes_explain_why_not_remote`（method）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:200`

### `test_internal_routes_absent_from_platform_table`（method）— 源码第 205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api_routes.py:205`
