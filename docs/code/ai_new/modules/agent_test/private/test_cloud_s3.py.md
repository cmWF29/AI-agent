---
source: ai_new/modules/agent_test/private/test_cloud_s3.py
hash: 1454991f92b922da8686e379463fa64723a119d5a650aa7e25606a9e2c4786a6
symbols:
- _make_ctx
- _loopback_transport
- __init__
- _tile
- read
- seek
- expected_hash
- setUpClass
- tearDownClass
- setUp
- _client
- _capturing_transport
- test_connection_and_empty_list
- test_put_get_head_roundtrip
- test_list_pagination
- test_delete_object
- test_multipart_upload_assembles
- test_multipart_resume_skips_done_parts
- test_multipart_5xx_retried_then_success
- test_abort_mid_part_resume_skips_done
- test_concurrent_eight_distinct_objects
- test_repeat_multipart_upload_single_version
- test_100mb_streaming_bounded_memory
- test_checksum_mismatch_reports_error
- test_429_backoff_retry_then_success
- test_signature_format_and_wrong_secret_rejected
- test_lazy_providers_wire_channels
- test_rate_gate_accepts_configured_limits
- test_real_endpoint_roundtrip
- setUpClass
- tearDownClass
- setUp
- tearDown
- _apply
- test_profile_save_connection_probe_persisted
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:30'
---

# test_cloud_s3.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

S3 通道验收：SigV4 签名互验、对象往返、分页、删除、分片、断点续传、校验和、退避重试、限流、配置者往返落库。

## 符号

### `_make_ctx`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:40`

### `_loopback_transport`（function）— 源码第 53 行
- 职责: 测试传输：经 loopback HTTP 打 stub；签名头/体原样保留，真过一遍网络栈。
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:53`

### `__init__`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:76`

### `_tile`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:82`

### `read`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:86`

### `seek`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:94`

### `expected_hash`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:97`

### `setUpClass`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:109`

### `tearDownClass`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:122`

### `setUp`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:130`

### `_client`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:141`

### `_capturing_transport`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:148`

### `test_connection_and_empty_list`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:162`

### `test_put_get_head_roundtrip`（method）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:168`

### `test_list_pagination`（method）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:185`

### `test_delete_object`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:195`

### `test_multipart_upload_assembles`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:203`

### `test_multipart_resume_skips_done_parts`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:217`

### `test_multipart_5xx_retried_then_success`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:264`

### `test_abort_mid_part_resume_skips_done`（method）— 源码第 295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:295`

### `test_concurrent_eight_distinct_objects`（method）— 源码第 332 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:332`

### `test_repeat_multipart_upload_single_version`（method）— 源码第 364 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:364`

### `test_100mb_streaming_bounded_memory`（method）— 源码第 380 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:380`

### `test_checksum_mismatch_reports_error`（method）— 源码第 409 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:409`

### `test_429_backoff_retry_then_success`（method）— 源码第 419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:419`

### `test_signature_format_and_wrong_secret_rejected`（method）— 源码第 433 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:433`

### `test_lazy_providers_wire_channels`（method）— 源码第 466 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:466`

### `test_rate_gate_accepts_configured_limits`（method）— 源码第 474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:474`

### `test_real_endpoint_roundtrip`（method）— 源码第 483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:483`

### `setUpClass`（method）— 源码第 516 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:516`

### `tearDownClass`（method）— 源码第 529 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:529`

### `setUp`（method）— 源码第 537 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:537`

### `tearDown`（method）— 源码第 548 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:548`

### `_apply`（method）— 源码第 551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:551`

### `test_profile_save_connection_probe_persisted`（method）— 源码第 556 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_s3.py:556`
