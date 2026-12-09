---
source: ai_new/modules/agent_test/private/test_cloud_edges2.py
hash: 69369cdec2865a054d5eaf1d9ddb84e1a24d146a09f5d04c0d89b3a4cb4cc2e5
symbols:
- setUpClass
- tearDownClass
- setUp
- tearDown
- _apply
- _save
- _stage_local_file
- test_load_state_and_mtime
- test_profile_save_without_credentials_and_delete_active
- test_collect_unknown_category_and_archive_match
- test_register_tools_without_toolbox
- test_remote_manifest_provider_and_decode_errors
- test_single_profile_fallback_and_revalidate
- test_seal_error_on_provider
- test_upload_guard_and_delete_failures
- test_manifest_put_exceptions
- test_delete_retry_paths
- test_retry_backoff_and_delete_backoff
- test_tools_skip_and_register
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:31'
---

# test_cloud_edges2.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

cloud 路由/装配边界：单 profile 兜底、端点复检、封装失败、上传/删除/清单异常与工具跳过。

## 符号

### `setUpClass`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:28`

### `tearDownClass`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:49`

### `setUp`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:56`

### `tearDown`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:70`

### `_apply`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:74`

### `_save`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:79`

### `_stage_local_file`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:95`

### `test_load_state_and_mtime`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:99`

### `test_profile_save_without_credentials_and_delete_active`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:123`

### `test_collect_unknown_category_and_archive_match`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:140`

### `test_register_tools_without_toolbox`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:149`

### `test_remote_manifest_provider_and_decode_errors`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:165`

### `test_single_profile_fallback_and_revalidate`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:181`

### `test_seal_error_on_provider`（method）— 源码第 202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:202`

### `test_upload_guard_and_delete_failures`（method）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:209`

### `test_manifest_put_exceptions`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:224`

### `test_delete_retry_paths`（method）— 源码第 248 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:248`

### `test_retry_backoff_and_delete_backoff`（method）— 源码第 262 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:262`

### `test_tools_skip_and_register`（method）— 源码第 305 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_edges2.py:305`
