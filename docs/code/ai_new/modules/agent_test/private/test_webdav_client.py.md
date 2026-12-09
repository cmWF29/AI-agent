---
source: ai_new/modules/agent_test/private/test_webdav_client.py
hash: 69e2796b0ec1c69fbcf17a8eab07dca7b5793e6312bd30d13039a7d769040953
symbols:
- digest
- base64_encode
- __init__
- sleep
- __init__
- getheader
- read
- __init__
- putrequest
- putheader
- endheaders
- send
- getresponse
- close
- __init__
- call
- client
- test_helpers_and_endpoint
- test_multistatus_and_capabilities
- test_digest_headers
- test_request_basic_and_digest_retry
- test_connection_head_propfind
- test_put_paths
- test_get_mkcol_delete
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:33'
---

# test_webdav_client.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

WebDAV 客户端：端点/解析、Digest、上传下载、MKCOL/DELETE 与重试退避。

## 符号

### `digest`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:18`

### `base64_encode`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:22`

### `__init__`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:27`

### `sleep`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:30`

### `__init__`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:35`

### `getheader`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:41`

### `read`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:44`

### `__init__`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:55`

### `putrequest`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:60`

### `putheader`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:63`

### `endheaders`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:66`

### `send`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:69`

### `getresponse`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:72`

### `close`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:75`

### `__init__`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:80`

### `call`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:83`

### `client`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:94`

### `test_helpers_and_endpoint`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:98`

### `test_multistatus_and_capabilities`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:128`

### `test_digest_headers`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:162`

### `test_request_basic_and_digest_retry`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:216`

### `test_connection_head_propfind`（method）— 源码第 245 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:245`

### `test_put_paths`（method）— 源码第 276 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:276`

### `test_get_mkcol_delete`（method）— 源码第 312 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_webdav_client.py:312`
