---
source: ai_new/modules/agent_test/private/test_archive.py
hash: 9d1a7842085c36b348611d76c4b7215d54502b272fadbfca0e9ff26c74899e75
symbols:
- json_encode
- json_decode
- yaml_decode
- call
- __init__
- own
- _ctx
- _default_cfg
- _ev
- test_cold_when_age_and_size_meet
- test_hot_within_grace_window
- test_below_age_threshold
- test_below_size_threshold
- test_gzip_roundtrip_text
- test_gzip_roundtrip_binary
- test_zstd_unavailable_falls_back_report
- test_hit_miss_and_entries_cap
- test_bytes_capacity_evicts
- setUp
- tearDown
- _write
- test_compress_then_transparent_read_identical
- test_compress_is_idempotent
- test_corrupt_companion_reports_checksum_mismatch
- test_read_lines_slice_and_total
- test_large_text_roundtrip
- test_index_query_rows_shape_and_status
- test_concurrent_reads_do_not_corrupt
- test_transparent_read_callers_need_no_awareness
- test_missing_index_raises_explicit_code
- test_companion_missing_raises_explicit_code
- test_corrupt_stream_carries_corrupt_code
- test_metrics_reports_real_storage_and_cache_numbers
- test_insufficient_samples_when_below_threshold
- test_percentiles_present_after_enough_samples
- test_ring_drops_oldest_beyond_capacity
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# test_archive.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

存储治理（archive）靶向测试：压缩/解压一致性、幂等、损坏校验、LRU、透明兼容。

## 符号

### `json_encode`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:25`

### `json_decode`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:28`

### `yaml_decode`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:34`

### `call`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:39`

### `__init__`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:49`

### `own`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:52`

### `_ctx`（function）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:56`

### `_default_cfg`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:65`

### `_ev`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:80`

### `test_cold_when_age_and_size_meet`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:84`

### `test_hot_within_grace_window`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:89`

### `test_below_age_threshold`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:94`

### `test_below_size_threshold`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:99`

### `test_gzip_roundtrip_text`（method）— 源码第 106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:106`

### `test_gzip_roundtrip_binary`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:113`

### `test_zstd_unavailable_falls_back_report`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:119`

### `test_hit_miss_and_entries_cap`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:127`

### `test_bytes_capacity_evicts`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:141`

### `setUp`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:150`

### `tearDown`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:158`

### `_write`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:161`

### `test_compress_then_transparent_read_identical`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:165`

### `test_compress_is_idempotent`（method）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:184`

### `test_corrupt_companion_reports_checksum_mismatch`（method）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:193`

### `test_read_lines_slice_and_total`（method）— 源码第 204 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:204`

### `test_large_text_roundtrip`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:213`

### `test_index_query_rows_shape_and_status`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:220`

### `test_concurrent_reads_do_not_corrupt`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:235`

### `test_transparent_read_callers_need_no_awareness`（method）— 源码第 257 行
- 职责: 写入 → 压缩 → 读回：字节完全一致，上层只走原有读出口，不感知压缩。
- 位置: `ai_new/modules/agent_test/private/test_archive.py:257`

### `test_missing_index_raises_explicit_code`（method）— 源码第 275 行
- 职责: 压缩流在磁盘上、索引记录缺失：抛明确错误码，不静默返空。
- 位置: `ai_new/modules/agent_test/private/test_archive.py:275`

### `test_companion_missing_raises_explicit_code`（method）— 源码第 291 行
- 职责: 索引在、压缩流文件被删：抛明确错误码，不静默当未归档。
- 位置: `ai_new/modules/agent_test/private/test_archive.py:291`

### `test_corrupt_stream_carries_corrupt_code`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:303`

### `test_metrics_reports_real_storage_and_cache_numbers`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:315`

### `test_insufficient_samples_when_below_threshold`（method）— 源码第 349 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:349`

### `test_percentiles_present_after_enough_samples`（method）— 源码第 358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:358`

### `test_ring_drops_oldest_beyond_capacity`（method）— 源码第 369 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive.py:369`
