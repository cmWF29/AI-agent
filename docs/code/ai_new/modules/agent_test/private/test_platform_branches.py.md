---
source: ai_new/modules/agent_test/private/test_platform_branches.py
hash: d9fe9fbb38840e530b03ad02d55b448447adaa4ca85a0081a3a0cad798885689
symbols:
- __init__
- test_posix_without_rsync_is_unsupported
- test_shutil_oserror_returns_rsync_error
- test_subprocess_success_partial_timeout_error_and_missing
- test_shutil_tree_remote_missing_and_single_file
- test_missing_af_unix_attribute
- test_bind_failure_and_cleanup_errors
- __init__
- __enter__
- __exit__
- assign
- close
- setUp
- tearDown
- _fake_k32
- test_posix_job_is_noop
- test_windows_job_lifecycle_and_failures
- test_probe_windows_true_false_and_exception
- _run
- _payload
- test_ready_false_and_job_error
- test_spawn_oserror_closes_job
- test_assign_false_kills_proc
- test_success_path_assigns_and_runs
- test_cap_nt_and_sandbox_info
- test_replace_retries_permission_error_on_windows
- test_replace_does_not_retry_on_posix
- test_read_retries_permission_error_on_windows
- test_read_raises_on_posix_without_retry
generated: gen_docs.py v1
updated_at: '2026-11-25T17:28:05'
---

# test_platform_branches.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

平台分支在 Linux 上也要被执行：Windows Job/盘符/探针失败路径用受控桩覆盖。

## 符号

### `__init__`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:27`

### `test_posix_without_rsync_is_unsupported`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:34`

### `test_shutil_oserror_returns_rsync_error`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:40`

### `test_subprocess_success_partial_timeout_error_and_missing`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:50`

### `test_shutil_tree_remote_missing_and_single_file`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:88`

### `test_missing_af_unix_attribute`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:108`

### `test_bind_failure_and_cleanup_errors`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:113`

### `__init__`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:122`

### `__enter__`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:128`

### `__exit__`（method）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:133`

### `assign`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:137`

### `close`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:141`

### `setUp`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:146`

### `tearDown`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:150`

### `_fake_k32`（method）— 源码第 153 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:153`

### `test_posix_job_is_noop`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:162`

### `test_windows_job_lifecycle_and_failures`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:173`

### `test_probe_windows_true_false_and_exception`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:203`

### `_run`（method）— 源码第 228 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:228`

### `_payload`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:231`

### `test_ready_false_and_job_error`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:235`

### `test_spawn_oserror_closes_job`（method）— 源码第 243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:243`

### `test_assign_false_kills_proc`（method）— 源码第 252 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:252`

### `test_success_path_assigns_and_runs`（method）— 源码第 265 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:265`

### `test_cap_nt_and_sandbox_info`（method）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:275`

### `test_replace_retries_permission_error_on_windows`（method）— 源码第 297 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:297`

### `test_replace_does_not_retry_on_posix`（method）— 源码第 310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:310`

### `test_read_retries_permission_error_on_windows`（method）— 源码第 317 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:317`

### `test_read_raises_on_posix_without_retry`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_platform_branches.py:323`
