---
source: ai_new/modules/agent_test/private/test_store_files_edges.py
hash: cf77532c5b8506dc3368f049135f7768e61780749cc3cc6562280d45e8371962
symbols:
- setUp
- p
- test_normal_replace
- test_zero_attempts_returns_none
- test_permission_error_reraises_on_non_windows
- test_windows_retries_then_succeeds
- test_windows_attempts_exhausted_reraises
- setUp
- test_write_text_atomic_cleans_tmp_when_rename_fails
- test_write_text_atomic_ok
- test_write_bytes_atomic_cleans_tmp_when_rename_fails
- test_write_bytes_atomic_ok
- test_append_text_atomic_cleans_tmp_and_keeps_existing
- test_plain_helpers
- test_zero_attempts_returns_none
- test_permission_error_reraises_on_non_windows
- test_windows_retries_then_succeeds
- test_windows_exhausted_reraises
- test_pack_skips_missing_dir_and_writes_files
- test_modules_root_and_missing_root
- test_remove_tree
generated: gen_docs.py v1
updated_at: '2026-11-26T10:31:00'
---

# test_store_files_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

store 文件原语边角：改名重试、原子写收尾、追加写、读重试、打包与 modules 根。

## 符号

### `setUp`（method）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:16`

### `p`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:19`

### `test_normal_replace`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:22`

### `test_zero_attempts_returns_none`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:28`

### `test_permission_error_reraises_on_non_windows`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:34`

### `test_windows_retries_then_succeeds`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:39`

### `test_windows_attempts_exhausted_reraises`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:54`

### `setUp`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:63`

### `test_write_text_atomic_cleans_tmp_when_rename_fails`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:66`

### `test_write_text_atomic_ok`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:72`

### `test_write_bytes_atomic_cleans_tmp_when_rename_fails`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:77`

### `test_write_bytes_atomic_ok`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:83`

### `test_append_text_atomic_cleans_tmp_and_keeps_existing`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:88`

### `test_plain_helpers`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:98`

### `test_zero_attempts_returns_none`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:107`

### `test_permission_error_reraises_on_non_windows`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:113`

### `test_windows_retries_then_succeeds`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:118`

### `test_windows_exhausted_reraises`（method）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:133`

### `test_pack_skips_missing_dir_and_writes_files`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:142`

### `test_modules_root_and_missing_root`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:155`

### `test_remove_tree`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_files_edges.py:161`
