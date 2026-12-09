---
source: ai_new/modules/agent_test/private/test_exec_edges.py
hash: 654c7830a690f3aa70661e3c2a8c5422867bb1eee0d4564f8d23fdbd1a1ce88b
symbols:
- __init__
- read
- __init__
- write
- drain
- close
- __init__
- wait
- kill
- __init__
- stream_put
- cancelled
- call
- __init__
- setUp
- tearDown
- test_virtual_cwd_and_bind_dst_rejected
- test_bwrap_builds_parent_dirs_and_binds
- test_missing_system_dirs_and_blank_env
- test_ensure_cwd_failure
- test_ensure_cwd_ok
- test_windows_bwrap_fails_closed_before_spawn
- test_job_closed_on_spawn_failure
- test_job_closed_on_success
- test_stdin_broken_pipe_swallowed
- test_stream_put_failure_does_not_break_run
- test_wait_timeout_then_timeout_kill
- test_pump_read_error_swallowed
- test_error_cap_truncates
- test_cancel_flag_present_but_not_cancelled
- test_cancel_with_id_and_start_stamp
- test_setup_and_route_run
- test_sync_shell_bridges_to_loop
generated: gen_docs.py v1
updated_at: '2026-11-26T10:01:00'
---

# test_exec_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

进程执行边角：bwrap 虚拟路径拒绝、ensure_cwd、Job 收口、stdin 断管与泵异常。

## 符号

### `__init__`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:19`

### `read`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:23`

### `__init__`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:32`

### `write`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:35`

### `drain`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:39`

### `close`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:43`

### `__init__`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:48`

### `wait`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:57`

### `kill`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:62`

### `__init__`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:68`

### `stream_put`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:73`

### `cancelled`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:78`

### `call`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:83`

### `__init__`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:88`

### `setUp`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:94`

### `tearDown`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:98`

### `test_virtual_cwd_and_bind_dst_rejected`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:101`

### `test_bwrap_builds_parent_dirs_and_binds`（method）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:110`

### `test_missing_system_dirs_and_blank_env`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:124`

### `test_ensure_cwd_failure`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:138`

### `test_ensure_cwd_ok`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:145`

### `test_windows_bwrap_fails_closed_before_spawn`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:154`

### `test_job_closed_on_spawn_failure`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:161`

### `test_job_closed_on_success`（method）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:172`

### `test_stdin_broken_pipe_swallowed`（method）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:185`

### `test_stream_put_failure_does_not_break_run`（method）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:191`

### `test_wait_timeout_then_timeout_kill`（method）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:199`

### `test_pump_read_error_swallowed`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:208`

### `test_error_cap_truncates`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:216`

### `test_cancel_flag_present_but_not_cancelled`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:224`

### `test_cancel_with_id_and_start_stamp`（method）— 源码第 234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:234`

### `test_setup_and_route_run`（method）— 源码第 247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:247`

### `test_sync_shell_bridges_to_loop`（method）— 源码第 263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_edges.py:263`
