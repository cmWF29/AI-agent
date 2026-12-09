---
source: ai_new/modules/agent_test/private/test_archive_edges.py
hash: b0de3c7da059ef9372e1c5bd79a5ad00cfd1274f57ec717078e556c29ef3dbf4
symbols:
- __init__
- exists
- read_text
- json_write
- rec
- test_load_missing_and_bad_shapes
- test_load_keeps_version
- test_save_defaults
- test_upsert_get_all_and_remove
- test_query_filters_sort_and_limit
- test_stats_and_summary
- test_lock_roundtrip
- test_enter_failure_releases_inproc_lock
- test_exit_without_oslock_and_with_fd
- test_capability_both_platforms
- test_percentile_empty
- test_record_ignores_invalid
- test_configure_shrinks
- test_hit_miss_and_mtime_invalidation
- test_put_replaces_and_evicts
generated: gen_docs.py v1
updated_at: '2026-11-26T10:30:59'
---

# test_archive_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

archive 边角：压缩索引容错/查询过滤、源文件锁失败收尾、时延分位与缓存淘汰。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:15`

### `exists`（method）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:24`

### `read_text`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:27`

### `json_write`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:30`

### `rec`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:35`

### `test_load_missing_and_bad_shapes`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:41`

### `test_load_keeps_version`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:52`

### `test_save_defaults`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:56`

### `test_upsert_get_all_and_remove`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:61`

### `test_query_filters_sort_and_limit`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:80`

### `test_stats_and_summary`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:96`

### `test_lock_roundtrip`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:109`

### `test_enter_failure_releases_inproc_lock`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:120`

### `test_exit_without_oslock_and_with_fd`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:130`

### `test_capability_both_platforms`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:142`

### `test_percentile_empty`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:154`

### `test_record_ignores_invalid`（method）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:157`

### `test_configure_shrinks`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:165`

### `test_hit_miss_and_mtime_invalidation`（method）— 源码第 178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:178`

### `test_put_replaces_and_evicts`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_edges.py:187`
