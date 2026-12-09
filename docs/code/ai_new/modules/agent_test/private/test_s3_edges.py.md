---
source: ai_new/modules/agent_test/private/test_s3_edges.py
hash: 6f4b6d8d78183ec40a230bfbdcff5c2b6f44100c768abe59b58aef48bef6189f
symbols:
- __init__
- call
- __init__
- _client
- _row
- test_parse_url_and_unquote
- test_classify_matrix
- test_rate_gate_blocks_when_full
- test_jitter_and_backoff
- test_request_rejects_bad_key
- test_head_without_checksum_and_failure
- test_get_uses_text_when_body_missing
- test_delete_failure
- test_part_read_and_stream_digest_break_on_empty
- test_put_over_max_body_raises
- test_put_single_failure
- _multipart_client
- test_init_multipart_failures
- test_multipart_rejects_empty_upload_id_from_init
- test_multipart_resume_int_id_and_complete_failure
- test_xml_parse_fallbacks
- test_request_without_signature
- test_retry_then_success
- test_list_keys_dedupes_and_caps_pages
generated: gen_docs.py v1
updated_at: '2026-11-26T08:19:13'
---

# test_s3_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

S3 通道边界：URL/解码、结果分类、限流闸门、退避、坏键、走文本体的 GET、

## 符号

### `__init__`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:19`

### `call`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:22`

### `__init__`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:45`

### `_client`（function）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:51`

### `_row`（function）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:57`

### `test_parse_url_and_unquote`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:64`

### `test_classify_matrix`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:72`

### `test_rate_gate_blocks_when_full`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:80`

### `test_jitter_and_backoff`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:108`

### `test_request_rejects_bad_key`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:118`

### `test_head_without_checksum_and_failure`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:122`

### `test_get_uses_text_when_body_missing`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:134`

### `test_delete_failure`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:139`

### `test_part_read_and_stream_digest_break_on_empty`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:143`

### `test_put_over_max_body_raises`（method）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:156`

### `test_put_single_failure`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:161`

### `_multipart_client`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:166`

### `test_init_multipart_failures`（method）— 源码第 170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:170`

### `test_multipart_rejects_empty_upload_id_from_init`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:181`

### `test_multipart_resume_int_id_and_complete_failure`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:187`

### `test_xml_parse_fallbacks`（method）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:199`

### `test_request_without_signature`（method）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:209`

### `test_retry_then_success`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:213`

### `test_list_keys_dedupes_and_caps_pages`（method）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_s3_edges.py:225`
