---
source: ai_new/modules/agent_test/private/test_cloud_seal.py
hash: 33dd84f3e7b23fc18f1247842d7b714b38bfa6e8de45d798b7c228d90bba8f09
symbols:
- _make_ctx
- setUp
- tearDown
- test_envelope_roundtrip_and_nonce_random
- test_aad_binds_profile_and_provider
- test_wrong_master_key_fails_authentication
- test_invalid_key_rejected_no_plaintext_fallback
- test_mask_helpers_expose_neither_key_nor_plaintext
- test_key_file_generated_with_0600_when_missing
- test_old_obfuscation_blob_rejected
- test_empty_secret_rejected
- test_seal_map_open_map_roundtrip
generated: gen_docs.py v1
updated_at: '2026-11-23T09:33:56'
---

# test_cloud_seal.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

凭证加密专项：AES-256-GCM v1 信封、密钥来源、AAD 绑定、脱敏不泄漏、旧格式拒绝。

## 符号

### `_make_ctx`（function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:28`

### `setUp`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:42`

### `tearDown`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:50`

### `test_envelope_roundtrip_and_nonce_random`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:58`

### `test_aad_binds_profile_and_provider`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:70`

### `test_wrong_master_key_fails_authentication`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:84`

### `test_invalid_key_rejected_no_plaintext_fallback`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:92`

### `test_mask_helpers_expose_neither_key_nor_plaintext`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:104`

### `test_key_file_generated_with_0600_when_missing`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:114`

### `test_old_obfuscation_blob_rejected`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:131`

### `test_empty_secret_rejected`（method）— 源码第 136 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:136`

### `test_seal_map_open_map_roundtrip`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_seal.py:141`
