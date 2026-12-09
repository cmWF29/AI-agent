---
source: ai_new/modules/agent/cloud/private/_providers.py
hash: 83f12faa3b5d71a481f78beccbe05f4cc5914a79f4a6211345a506703ec3cfe3
symbols:
- __init__
- test_connection
- list_keys
- put
- get
- delete
- __init__
- _transient
- test_connection
- list_keys
- put
- get
- delete
- _url
- _max_body
- _guard_redirect
- test_connection
- list_keys
- put
- get
- delete
- __init__
- test_connection
- list_keys
- put
- get
- delete
- __init__
- write
- __init__
- _client
- test_connection
- list_keys
- put
- get
- delete
- head
- _client
- test_connection
- list_keys
- put
- get
- delete
- _build_s3
- _build_webdav
- build
- provider_meta
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _providers.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

Provider 适配层：统一连接/上传/下载/列目录/删除/校验接口与注册表。

## 符号

### `__init__`（method）— 源码第 13 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:13`

### `test_connection`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:21`

### `list_keys`（method）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:24`

### `put`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:27`

### `get`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:30`

### `delete`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:33`

### `__init__`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:40`

### `_transient`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:47`

### `test_connection`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:53`

### `list_keys`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:57`

### `put`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:64`

### `get`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:76`

### `delete`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:83`

### `_url`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:96`

### `_max_body`（method）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:102`

### `_guard_redirect`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:105`

### `test_connection`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:112`

### `list_keys`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:119`

### `put`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:128`

### `get`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:141`

### `delete`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:154`

### `__init__`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:165`

### `test_connection`（method）— 源码第 169 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:169`

### `list_keys`（method）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:172`

### `put`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:175`

### `get`（method）— 源码第 178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:178`

### `delete`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:181`

### `__init__`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:196`

### `write`（method）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:199`

### `__init__`（method）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:206`

### `_client`（method）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:209`

### `test_connection`（method）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:214`

### `list_keys`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:217`

### `put`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:220`

### `get`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:224`

### `delete`（method）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:227`

### `head`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:230`

### `_client`（method）— 源码第 237 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:237`

### `test_connection`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:254`

### `list_keys`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:257`

### `put`（method）— 源码第 269 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:269`

### `get`（method）— 源码第 277 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:277`

### `delete`（method）— 源码第 287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:287`

### `_build_s3`（function）— 源码第 294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:294`

### `_build_webdav`（function）— 源码第 300 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:300`

### `build`（function）— 源码第 322 行
- 职责: 按提供方类型构造实例；惰性通道模块缺失回落占位；未知类型抛 ProviderError。
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:322`

### `provider_meta`（function）— 源码第 336 行
- 职责: 提供方清单元数据（只读）：类型、通道、落地状态、备注。
- 位置: `ai_new/modules/agent/cloud/private/_providers.py:336`
