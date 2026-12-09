---
source: ai_new/modules/agent_common/api/private/_transport.py
hash: 5d59d8bdfe8bc2f2bd2b7dd933207f1d4225b38b565193c2363c06dda327f62a
symbols:
- __init__
- bindings
- reload
- listen
- kind_for
- describe
- _timeout
- send
- notify
- _pack
- _unpack
- _unix
- _tcp
- _roundtrip
- _next_seq
- _shm_lock
- _shm
- _shm_once
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _transport.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

通信是抽象：同一份模板代码，换部署只重编绑定。

## 符号

### `__init__`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:30`

### `bindings`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:36`

### `reload`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:43`

### `listen`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:46`

### `kind_for`（method）— 源码第 49 行
- 职责: 返回 (通道, 地址)。地址从 listen 段取：同机通道只有一个入口，换端口改部署意图。
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:49`

### `describe`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:70`

### `_timeout`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:76`

### `send`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:84`

### `notify`（method）— 源码第 97 行
- 职责: 单向投递：不解析应答，只承诺"已发出"。
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:97`

### `_pack`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:115`

### `_unpack`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:125`

### `_unix`（method）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:133`

### `_tcp`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:167`

### `_roundtrip`（method）— 源码第 183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:183`

### `_next_seq`（method）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:193`

### `_shm_lock`（method）— 源码第 197 行
- 职责: 信箱是单槽：写请求到读到应答必须整段独占，否则并发两方互相覆盖（R-11）。
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:197`

### `_shm`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:221`

### `_shm_once`（method）— 源码第 236 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_transport.py:236`
