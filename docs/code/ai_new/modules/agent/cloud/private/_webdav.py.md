---
source: ai_new/modules/agent/cloud/private/_webdav.py
hash: 243718ecb3828315d46e08c54343271f4ba41b7e211ee619a5cfb93886785721
symbols:
- __init__
- sanitize_key
- validate_endpoint
- _parse_digest_challenge
- _map_status
- _http_fail
- _href_to_rel
- _parse_multistatus
- __init__
- _build_ssl_context
- _connect
- _rewind
- _digest_hex
- _b64_encode
- _sleep
- _basic_header
- _entity_md5
- _digest_header
- _send
- _request
- _drain
- _require_key
- _path
- _ensure_parents
- test_connection
- head
- propfind
- put
- put_resumable
- get
- mkcol
- delete
- _backoff_delay
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:23'
---

# _webdav.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

WebDAV 通道：客户端（PROPFIND / PUT / GET / MKCOL / DELETE / HEAD）。

## 符号

### `__init__`（method）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:102`

### `sanitize_key`（function）— 源码第 108 行
- 职责: 远端对象键校验：委托 ``_guard``；返回规范化 posix 键或 None。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:108`

### `validate_endpoint`（function）— 源码第 113 行
- 职责: 端点协议 / 主机校验：委托 ``_guard.validate_endpoint``，返回其判定结构。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:113`

### `_parse_digest_challenge`（function）— 源码第 120 行
- 职责: 解析 ``WWW-Authenticate: Digest ...``；非 Digest / 缺 nonce 返回 None。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:120`

### `_map_status`（function）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:137`

### `_http_fail`（function）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:145`

### `_href_to_rel`（function）— 源码第 156 行
- 职责: 把响应 href 归一到相对远端根的键；根自身返回 None。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:156`

### `_parse_multistatus`（function）— 源码第 168 行
- 职责: 解析 207 multistatus XML；DOCTYPE / 实体声明直接拒绝，防 XXE 展开。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:168`

### `__init__`（method）— 源码第 207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:207`

### `_build_ssl_context`（method）— 源码第 247 行
- 职责: 构造 TLS 上下文：自定义 CA 优先，其次 SSL_CERT_FILE，缺省系统信任链。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:247`

### `_connect`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:254`

### `_rewind`（method）— 源码第 263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:263`

### `_digest_hex`（method）— 源码第 272 行
- 职责: 摘要经 codec 能力；适配对象优先，其次 ctx.api.call。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:272`

### `_b64_encode`（method）— 源码第 284 行
- 职责: base64 编码经 codec 能力；适配对象优先，其次 ctx.api.call。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:284`

### `_sleep`（method）— 源码第 295 行
- 职责: 等待经 clock 能力；适配对象优先，其次 ctx.api.call。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:295`

### `_basic_header`（method）— 源码第 305 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:305`

### `_entity_md5`（method）— 源码第 309 行
- 职责: 实体正文 MD5（auth-int 用）：分块流过本地增量哈希，不保留整对象。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:309`

### `_digest_header`（method）— 源码第 324 行
- 职责: 按 RFC 2617 计算 Digest 响应头。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:324`

### `_send`（method）— 源码第 370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:370`

### `_request`（method）— 源码第 385 行
- 职责: 发起请求；401 且支持 Digest 时按 challenge 重试一次。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:385`

### `_drain`（method）— 源码第 417 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:417`

### `_require_key`（method）— 源码第 425 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:425`

### `_path`（method）— 源码第 432 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:432`

### `_ensure_parents`（method）— 源码第 436 行
- 职责: 逐级 MKCOL 父集合；405/已存在视为成功。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:436`

### `test_connection`（method）— 源码第 453 行
- 职责: 探活：HEAD 根路径；返回结构化结果，不抛掀翻路由层。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:453`

### `head`（method）— 源码第 464 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:464`

### `propfind`（method）— 源码第 476 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:476`

### `put`（method）— 源码第 488 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:488`

### `put_resumable`（method）— 源码第 552 行
- 职责: 标准 WebDAV 无服务端拼接：退化为整对象流式 PUT（带退避重试）。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:552`

### `get`（method）— 源码第 562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:562`

### `mkcol`（method）— 源码第 590 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:590`

### `delete`（method）— 源码第 598 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:598`

### `_backoff_delay`（method）— 源码第 609 行
- 职责: 指数退避：base * 2^attempt，封顶 cap；与 _pure 口径一致。
- 位置: `ai_new/modules/agent/cloud/private/_webdav.py:609`
