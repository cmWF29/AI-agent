---
source: scripts/s3_stub.py
hash: 0ce30611f7967cbd0e297ad6abbf980ffc4d6f2f5631799b7f7474623329a05e
symbols:
- _pct_encode
- _canonical_query
- _sha256_hex
- verify_signature
- __init__
- record
- log_message
- _store
- _read_body
- _send_xml
- _send_object
- _fault_or_verify
- _route
- do_GET
- do_HEAD
- do_PUT
- do_DELETE
- do_POST
- _object
- _handle_put
- _handle_list
- _handle_init
- _handle_upload_part
- _handle_complete
- make_server
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:31'
---

# s3_stub.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本地 S3 兼容 stub：真校验 SigV4 签名，供 cloud S3 通道验收（不连真实云）。

## 符号

### `_pct_encode`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:41`

### `_canonical_query`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:52`

### `_sha256_hex`（function）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:57`

### `verify_signature`（function）— 源码第 63 行
- 职责: 独立校验 SigV4；返回 ``(ok, reason)``。对不上签名/规范串即 ``ok=False``。
- 位置: `scripts/s3_stub.py:63`

### `__init__`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:128`

### `record`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:138`

### `log_message`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:146`

### `_store`（method）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:151`

### `_read_body`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:154`

### `_send_xml`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:158`

### `_send_object`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:166`

### `_fault_or_verify`（method）— 源码第 180 行
- 职责: 先故障注入（429），再签名校验；返回 True 表示已应答。
- 位置: `scripts/s3_stub.py:180`

### `_route`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:201`

### `do_GET`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:208`

### `do_HEAD`（method）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:225`

### `do_PUT`（method）— 源码第 241 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:241`

### `do_DELETE`（method）— 源码第 253 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:253`

### `do_POST`（method）— 源码第 267 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:267`

### `_object`（method）— 源码第 283 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:283`

### `_handle_put`（method）— 源码第 289 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:289`

### `_handle_list`（method）— 源码第 310 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:310`

### `_handle_init`（method）— 源码第 338 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:338`

### `_handle_upload_part`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:350`

### `_handle_complete`（method）— 源码第 366 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:366`

### `make_server`（function）— 源码第 402 行
- 职责: 构造 stub HTTP 服务（未启动）；测试在后台线程 ``serve_forever``。
- 位置: `scripts/s3_stub.py:402`

### `main`（function）— 源码第 411 行
- 职责: （无 docstring）
- 位置: `scripts/s3_stub.py:411`
