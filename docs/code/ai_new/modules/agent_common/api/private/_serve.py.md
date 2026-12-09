---
source: ai_new/modules/agent_common/api/private/_serve.py
hash: 3f9d378689f22fcea531434e2e773a30f2c0aea321928569bd4ad86eb971f9ae
symbols:
- __init__
- start
- stop
- handle
- _encode
- _start_unix
- _start_unix_tcp_fallback
- _start_tcp
- _accept
- _serve_one
- _start_shm
- _shm_loop
- kinds_in
- _ensure_shm_file
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _serve.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

通信的服务端：把本进程的路由挂到本机 IPC 上。

## 符号

### `__init__`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:33`

### `start`（method）— 源码第 41 行
- 职责: kinds：绑定里实际出现的通道集合，只开用到的那些。
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:41`

### `stop`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:58`

### `handle`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:76`

### `_encode`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:104`

### `_start_unix`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:108`

### `_start_unix_tcp_fallback`（method）— 源码第 129 行
- 职责: 无 AF_UNIX 的平台：绑 loopback 随机端口，地址写侧车文件供客户端回连。
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:129`

### `_start_tcp`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:142`

### `_accept`（method）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:159`

### `_serve_one`（method）— 源码第 169 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:169`

### `_start_shm`（method）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:182`

### `_shm_loop`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:195`

### `kinds_in`（function）— 源码第 240 行
- 职责: 绑定里实际用到的通道（direct 不需要监听）。
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:240`

### `_ensure_shm_file`（function）— 源码第 253 行
- 职责: 建信箱文件并钉权限 0600：旧实现只建文件不设权限（R-04），同机任何用户可读。
- 位置: `ai_new/modules/agent_common/api/private/_serve.py:253`
