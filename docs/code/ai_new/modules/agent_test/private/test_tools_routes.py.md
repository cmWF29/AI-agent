---
source: ai_new/modules/agent_test/private/test_tools_routes.py
hash: a6a1574e3db782b16e17d088ae6e2068ca811eb31ddad82f1da3e4e999099d64
symbols:
- __init__
- __init__
- call
- acall
- register
- __init__
- acall
- __init__
- run
- setUp
- test_register_duplicate_list_and_tools_for
- test_builtin_tools_open_to_all_kinds
- test_pick_open_no_allow_no_kind_filter
- test_execute_missing_and_session_defaults
- test_execute_demand_defer_and_async_runtime
- test_execute_sync_function
- setUp
- test_no_project_and_modes
- test_outside_and_allowed
- test_tool_shell_argv_cwd_and_exec
- test_repo_read_allowlist_and_denies
- _ctx
- test_project_external
- test_pick
- test_execute_disabled_unready_and_builtin
- test_execute_external_and_missing
- test_snapshot_dedup_and_empty
- test_external_run_known_unknown
- test_list_scope_and_deps
- test_install_missing
- test_setup_start_register_shell
generated: gen_docs.py v1
updated_at: '2026-11-26T01:27:25'
---

# test_tools_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工具模块路由/注册表：shell cwd 收口、依赖盘点、外部占位、执行权限与缺省参数。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:15`

### `__init__`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:23`

### `call`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:29`

### `acall`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:38`

### `register`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:49`

### `__init__`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:55`

### `acall`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:58`

### `__init__`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:66`

### `run`（function）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:74`

### `setUp`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:79`

### `test_register_duplicate_list_and_tools_for`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:84`

### `test_builtin_tools_open_to_all_kinds`（method）— 源码第 94 行
- 职责: 工具可用性不做会话类型收口：内置工具对任何会话类型都可见可执行。
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:94`

### `test_pick_open_no_allow_no_kind_filter`（method）— 源码第 107 行
- 职责: pick 不再按岗位名单/会话类型裁剪：全量放行，项目禁用由路由层收口。
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:107`

### `test_execute_missing_and_session_defaults`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:115`

### `test_execute_demand_defer_and_async_runtime`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:140`

### `test_execute_sync_function`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:148`

### `setUp`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:154`

### `test_no_project_and_modes`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:162`

### `test_outside_and_allowed`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:181`

### `test_tool_shell_argv_cwd_and_exec`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:195`

### `test_repo_read_allowlist_and_denies`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:224`

### `_ctx`（method）— 源码第 288 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:288`

### `test_project_external`（method）— 源码第 320 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:320`

### `test_pick`（method）— 源码第 329 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:329`

### `test_execute_disabled_unready_and_builtin`（method）— 源码第 337 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:337`

### `test_execute_external_and_missing`（method）— 源码第 352 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:352`

### `test_snapshot_dedup_and_empty`（method）— 源码第 361 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:361`

### `test_external_run_known_unknown`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:371`

### `test_list_scope_and_deps`（method）— 源码第 379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:379`

### `test_install_missing`（method）— 源码第 389 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:389`

### `test_setup_start_register_shell`（method）— 源码第 404 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_routes.py:404`
