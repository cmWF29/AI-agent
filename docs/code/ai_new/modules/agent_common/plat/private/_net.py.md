---
source: ai_new/modules/agent_common/plat/private/_net.py
hash: 5f757e547c39e856bce4becf381077a50afc8e1b2979da40128f406b43710b14
symbols:
- _probe_unix_socket
- supports_unix_socket
- default_transport
- transport_capability
- loopback_listen
- addr_file_for
- write_addr_file
- read_addr_file
- connect_loopback
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:29'
---

# _net.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-plat.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本机传输的平台适配：Unix domain socket / loopback TCP 收口到同一 API。

## 符号

### `_probe_unix_socket`（function）— 源码第 22 行
- 职责: 实际建监听并回连一次；不靠 ``os.name`` 猜能力。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:22`

### `supports_unix_socket`（function）— 源码第 61 行
- 职责: 本机 AF_UNIX 是否真的可用；首次探测后进程内缓存。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:61`

### `default_transport`（function）— 源码第 69 行
- 职责: 当前本机通道默认档位。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:69`

### `transport_capability`（function）— 源码第 74 行
- 职责: 传输档位上报：支持哪些本机通道、当前默认走哪条。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:74`

### `loopback_listen`（function）— 源码第 88 行
- 职责: 绑 loopback 随机端口；返回 ``(socket, host, port)``。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:88`

### `addr_file_for`（function）— 源码第 110 行
- 职责: Unix 路径对应的 loopback 连接文件路径（端口侧车文件）。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:110`

### `write_addr_file`（function）— 源码第 115 行
- 职责: 连接文件记录 loopback 地址（``host:port``），供对端回连。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:115`

### `read_addr_file`（function）— 源码第 121 行
- 职责: 读连接文件 -> ``(host, port)``；不存在/损坏返回 None。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:121`

### `connect_loopback`（function）— 源码第 133 行
- 职责: 连到 loopback 监听；返回已连接 socket。
- 位置: `ai_new/modules/agent_common/plat/private/_net.py:133`
