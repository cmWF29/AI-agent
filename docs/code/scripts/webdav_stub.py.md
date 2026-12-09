---
source: scripts/webdav_stub.py
hash: d919548abf44e24a6d736a49f0693d7c68867f605198ca3072de5b54bb0f1395
symbols:
- _md5_hex
- _parse_digest_header
- _xml_escape
- __init__
- resolve
- _etag
- log_message
- _send
- _read_body
- _digest_valid
- _authorized
- do_PROPFIND
- do_PUT
- do_OPTIONS
- do_MOVE
- do_GET
- do_HEAD
- do_MKCOL
- do_DELETE
- _propfind_body
- start_stub
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:32'
---

# webdav_stub.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本地 WebDAV stub：PROPFIND / PUT / GET / MKCOL / DELETE / HEAD，供离线测试与验收复用。

## 符号

### `_md5_hex`（function）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:42`

### `_parse_digest_header`（function）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:48`

### `_xml_escape`（function）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:55`

### `__init__`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:63`

### `resolve`（method）— 源码第 77 行
- 职责: URL 路径 → 本地绝对路径；穿越 / 越出根目录返回 None。
- 位置: `scripts/webdav_stub.py:77`

### `_etag`（function）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:90`

### `log_message`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:103`

### `_send`（method）— 源码第 106 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:106`

### `_read_body`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:117`

### `_digest_valid`（method）— 源码第 121 行
- 职责: 独立复算 RFC 2617 Digest（auth / auth-int），与客户端实现互验。
- 位置: `scripts/webdav_stub.py:121`

### `_authorized`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:146`

### `do_PROPFIND`（method）— 源码第 198 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:198`

### `do_PUT`（method）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:215`

### `do_OPTIONS`（method）— 源码第 243 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:243`

### `do_MOVE`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:254`

### `do_GET`（method）— 源码第 288 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:288`

### `do_HEAD`（method）— 源码第 322 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:322`

### `do_MKCOL`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:336`

### `do_DELETE`（method）— 源码第 351 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:351`

### `_propfind_body`（method）— 源码第 368 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:368`

### `start_stub`（function）— 源码第 401 行
- 职责: 起桩服务（守护线程），返回 ``(server, thread, base_url)``。
- 位置: `scripts/webdav_stub.py:401`

### `main`（function）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `scripts/webdav_stub.py:414`
