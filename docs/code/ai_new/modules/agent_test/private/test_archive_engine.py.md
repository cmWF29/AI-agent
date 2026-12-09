---
source: ai_new/modules/agent_test/private/test_archive_engine.py
hash: a70cc04d5831ed576df974f9cc33ecf1e6e38d5d18bc57306312098dfb8aeb75
symbols:
- __init__
- call
- own
- exists
- read_text
- json_write
- yaml_read
- json_decode
- setUp
- tearDown
- _file
- test_scan_helpers_and_layers
- test_compress_resolve_and_observe
- test_compress_idempotent_and_explicit_paths
- test_register_raw_and_index_failures
- test_corrupt_index_and_cleanup_temp
- test_original_file_read_and_metrics_ok
- test_compress_oserror_retry_then_success
- test_replace_and_checksum_mismatch
- test_digest_failure_and_bad_stream
- test_cleanup_unlink_oserror
- test_resolve_corrupt_cases
- test_resolve_checksum_mismatch_and_cached_compressed
generated: gen_docs.py v1
updated_at: '2026-11-25T23:05:41'
---

# test_archive_engine.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

archive 压缩引擎闭环：扫描、压缩、透明读、观测与索引查询，全部落在临时数据根。

## 符号

### `__init__`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:19`

### `call`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:31`

### `own`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:41`

### `exists`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:44`

### `read_text`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:47`

### `json_write`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:51`

### `yaml_read`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:54`

### `json_decode`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:58`

### `setUp`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:66`

### `tearDown`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:78`

### `_file`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:85`

### `test_scan_helpers_and_layers`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:92`

### `test_compress_resolve_and_observe`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:118`

### `test_compress_idempotent_and_explicit_paths`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:155`

### `test_register_raw_and_index_failures`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:164`

### `test_corrupt_index_and_cleanup_temp`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:180`

### `test_original_file_read_and_metrics_ok`（method）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:214`

### `test_compress_oserror_retry_then_success`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:224`

### `test_replace_and_checksum_mismatch`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:242`

### `test_digest_failure_and_bad_stream`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:291`

### `test_cleanup_unlink_oserror`（method）— 源码第 305 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:305`

### `test_resolve_corrupt_cases`（method）— 源码第 320 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:320`

### `test_resolve_checksum_mismatch_and_cached_compressed`（method）— 源码第 349 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_engine.py:349`
