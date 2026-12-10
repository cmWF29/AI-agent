---
source: ai_new/modules/agent_test/private/test_store_panel.py
hash: 948990562b728fa8ddba34f1c91f9071bae14856aa466d0ab585832a4d1c96c2
symbols:
- __init__
- json_decode
- json_encode
- yaml_encode
- __init__
- register
- call
- now
- setUp
- tearDown
- test_setup_and_helpers
- test_module_data_basics
- test_module_data_codec_failures_and_bytes
- test_route_read_write_cas_and_remove
- test_routes_glob_walk_text_bytes
- test_text_locks_revision_remove_dir_archive
- test_write_workspace_text_paths_and_mirror
- test_repo_text_pack_workspace_resolve
- setUp
- tearDown
- test_first_write_needs_explicit_create
- test_missing_fn_still_rejected
generated: gen_docs.py v1
updated_at: '2026-11-25T23:05:42'
---

# test_store_panel.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

store 面板与数据路由：路径推导、文本/字节读写、CAS、修订、遍历与删除。

## 符号

### `__init__`（method）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:20`

### `json_decode`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:29`

### `json_encode`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:35`

### `yaml_encode`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:42`

### `__init__`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:49`

### `register`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:59`

### `call`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:64`

### `now`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:73`

### `setUp`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:78`

### `tearDown`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:87`

### `test_setup_and_helpers`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:94`

### `test_module_data_basics`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:127`

### `test_module_data_codec_failures_and_bytes`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:161`

### `test_route_read_write_cas_and_remove`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:173`

### `test_routes_glob_walk_text_bytes`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:230`

### `test_text_locks_revision_remove_dir_archive`（method）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:274`

### `test_write_workspace_text_paths_and_mirror`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:311`

### `test_repo_text_pack_workspace_resolve`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:350`

### `setUp`（method）— 源码第 383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:383`

### `tearDown`（method）— 源码第 401 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:401`

### `test_first_write_needs_explicit_create`（method）— 源码第 408 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:408`

### `test_missing_fn_still_rejected`（method）— 源码第 420 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_panel.py:420`
