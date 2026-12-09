---
source: ai_new/modules/agent_test/private/test_cloud_webdav.py
hash: 70b64bc2e5da7be72f874eb1491d6eb664ae83e077305a6a544b46167d39760b
symbols:
- __init__
- write
- hexdigest
- __init__
- _tile
- read
- seek
- expected_hash
- digest
- base64_encode
- sleep
- _make_self_signed_cert
- setUp
- tearDown
- _client
- test_nested_put_creates_parent_collections
- test_propfind_lists_directory
- test_put_get_roundtrip
- test_put_skips_identical
- test_mkcol_conflict_409
- test_delete_not_found
- test_digest_401_retry
- test_digest_auth_int_entity_hash
- test_xxe_payload_rejected
- test_traversal_key_rejected
- test_capability_missing_when_not_injected
- test_key_guard_delegates
- test_large_file_streaming_bounded_memory
- test_range_resume_partial
- test_resumable_degrades_to_single_stream_put
- test_custom_ca_trust_chain
- test_probe_reports_availability
- test_sync_idempotent_when_available
- test_windows_shutil_fallback_local_tree
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:30'
---

# test_cloud_webdav.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

WebDAV / rsync 通道验收：本地 HTTP stub 真按协议语义响应，不连外网。

## 符号

### `__init__`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:35`

### `write`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:39`

### `hexdigest`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:43`

### `__init__`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:50`

### `_tile`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:56`

### `read`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:60`

### `seek`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:68`

### `expected_hash`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:71`

### `digest`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:84`

### `base64_encode`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:87`

### `sleep`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:94`

### `_make_self_signed_cert`（function）— 源码第 98 行
- 职责: 用 openssl 生成自签证书 + 私钥（IP SAN 指向 127.0.0.1）。
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:98`

### `setUp`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:112`

### `tearDown`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:118`

### `_client`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:123`

### `test_nested_put_creates_parent_collections`（method）— 源码第 132 行
- 职责: 真 WebDAV 的 PUT 不会自动建父集合；缺父层级会 409。
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:132`

### `test_propfind_lists_directory`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:148`

### `test_put_get_roundtrip`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:162`

### `test_put_skips_identical`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:180`

### `test_mkcol_conflict_409`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:192`

### `test_delete_not_found`（method）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:200`

### `test_digest_401_retry`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:213`

### `test_digest_auth_int_entity_hash`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:224`

### `test_xxe_payload_rejected`（method）— 源码第 236 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:236`

### `test_traversal_key_rejected`（method）— 源码第 259 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:259`

### `test_capability_missing_when_not_injected`（method）— 源码第 278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:278`

### `test_key_guard_delegates`（method）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:285`

### `test_large_file_streaming_bounded_memory`（method）— 源码第 294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:294`

### `test_range_resume_partial`（method）— 源码第 326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:326`

### `test_resumable_degrades_to_single_stream_put`（method）— 源码第 338 行
- 职责: 标准 WebDAV 无服务端拼接，put_resumable 必须整对象 PUT。
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:338`

### `test_custom_ca_trust_chain`（method）— 源码第 379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:379`

### `test_probe_reports_availability`（method）— 源码第 421 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:421`

### `test_sync_idempotent_when_available`（method）— 源码第 435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:435`

### `test_windows_shutil_fallback_local_tree`（method）— 源码第 473 行
- 职责: 无 rsync 的 Windows：同接口本地树同步，含尾斜杠、覆盖与 --delete。
- 位置: `ai_new/modules/agent_test/private/test_cloud_webdav.py:473`
