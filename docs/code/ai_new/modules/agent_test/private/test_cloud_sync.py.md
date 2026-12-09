---
source: ai_new/modules/agent_test/private/test_cloud_sync.py
hash: 5718fcc64bc69436813de90d1414133bda4c1a354f4963efa509ed4b6a84f546
symbols:
- _global_caller
- setUpClass
- tearDownClass
- setUp
- _apply
- _save
- _stage
- _run
- test_manifest_records_digest_size_mtime
- test_remote_identical_skipped_without_repush
- test_backoff_delays_capped_at_base
- test_failed_entry_resumes_only_pending
- _state
- _write_state
- test_remote_manifest_is_authoritative_across_local_cache_loss
- test_remote_manifest_detects_external_modification
- test_manifest_commit_failure_is_retryable_and_not_reported_success
- test_local_deletion_requires_prune_and_then_removes_remote_object
- test_ledger_counts_and_legacy_aliases
generated: gen_docs.py v1
updated_at: '2026-11-23T10:46:46'
---

# test_cloud_sync.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

增量同步专项：清单三件套、远端幂等跳过、退避上限、断点续传、台账计数。

## 符号

### `_global_caller`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:26`

### `setUpClass`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:33`

### `tearDownClass`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:53`

### `setUp`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:60`

### `_apply`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:69`

### `_save`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:74`

### `_stage`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:87`

### `_run`（method）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:91`

### `test_manifest_records_digest_size_mtime`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:101`

### `test_remote_identical_skipped_without_repush`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:122`

### `test_backoff_delays_capped_at_base`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:143`

### `test_failed_entry_resumes_only_pending`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:155`

### `_state`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:187`

### `_write_state`（method）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:191`

### `test_remote_manifest_is_authoritative_across_local_cache_loss`（method）— 源码第 195 行
- 职责: 模拟另一台机器/本地缓存丢失：远端 manifest 仍能证明对象已同步。
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:195`

### `test_remote_manifest_detects_external_modification`（method）— 源码第 208 行
- 职责: 远端对象被外部改过、manifest 还是旧摘要：计划必须报冲突，不静默覆盖。
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:208`

### `test_manifest_commit_failure_is_retryable_and_not_reported_success`（method）— 源码第 222 行
- 职责: 对象传完但权威 manifest 写失败：本轮不得报成功，下一轮只重试 manifest。
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:222`

### `test_local_deletion_requires_prune_and_then_removes_remote_object`（method）— 源码第 238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:238`

### `test_ledger_counts_and_legacy_aliases`（method）— 源码第 261 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_sync.py:261`
