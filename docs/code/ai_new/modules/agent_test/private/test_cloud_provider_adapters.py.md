---
source: ai_new/modules/agent_test/private/test_cloud_provider_adapters.py
hash: 25415a128392388b01ca98d726cd8a2b60efec6521948773430ff463085d567d
symbols:
- __init__
- test_connection
- list_keys
- put
- get
- delete
- head
- propfind
- call
- __init__
- test_s3_adapter
- test_webdav_list
- test_webdav_put_get_delete
- test_build_and_meta
- __init__
- call
- test_base_not_implemented
- test_fake_provider
- test_http_dir_provider
- test_pending
generated: gen_docs.py v1
updated_at: '2026-11-26T00:18:10'
---

# test_cloud_provider_adapters.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

提供方适配：S3/WebDAV 统一接口桥、列表与上传下载失败归一、惰性构建回落。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:15`

### `test_connection`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:18`

### `list_keys`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:21`

### `put`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:25`

### `get`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:29`

### `delete`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:35`

### `head`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:38`

### `propfind`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:41`

### `call`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:48`

### `__init__`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:53`

### `test_s3_adapter`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:58`

### `test_webdav_list`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:72`

### `test_webdav_put_get_delete`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:80`

### `test_build_and_meta`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:96`

### `__init__`（method）— 源码第 126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:126`

### `call`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:130`

### `test_base_not_implemented`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:138`

### `test_fake_provider`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:146`

### `test_http_dir_provider`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:164`

### `test_pending`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_provider_adapters.py:196`
