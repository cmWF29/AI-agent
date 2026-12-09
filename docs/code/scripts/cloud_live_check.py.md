---
source: scripts/cloud_live_check.py
hash: d4e1fb9ef081718553e8538523f769857d286db488d9018f78cb6671f0af1f83
symbols:
- __init__
- __init__
- call
- digest
- base64_encode
- sleep
- __init__
- write
- hexdigest
- __init__
- _tile
- read
- seek
- expected_hash
- _http_transport
- _check
- run_s3
- run_dav
- _collect
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T15:23:50'
---

# cloud_live_check.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

云端通道真实凭据往返自检：不连桩，按环境变量对接真实 S3 / WebDAV。

## 符号

### `__init__`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:64`

### `__init__`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:76`

### `call`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:79`

### `digest`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:104`

### `base64_encode`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:108`

### `sleep`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:113`

### `__init__`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:120`

### `write`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:124`

### `hexdigest`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:128`

### `__init__`（method）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:135`

### `_tile`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:141`

### `read`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:144`

### `seek`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:152`

### `expected_hash`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:155`

### `_http_transport`（function）— 源码第 167 行
- 职责: 标准库 HTTP 传输：返回 S3 客户端约定的行结果字典。
- 位置: `scripts/cloud_live_check.py:167`

### `_check`（function）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:193`

### `run_s3`（function）— 源码第 198 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:198`

### `run_dav`（function）— 源码第 270 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:270`

### `_collect`（function）— 源码第 323 行
- 职责: 读取环境变量；返回 (values, missing)。missing 为未配置的变量名列表。
- 位置: `scripts/cloud_live_check.py:323`

### `main`（function）— 源码第 335 行
- 职责: （无 docstring）
- 位置: `scripts/cloud_live_check.py:335`
