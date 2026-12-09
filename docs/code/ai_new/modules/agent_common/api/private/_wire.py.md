---
source: ai_new/modules/agent_common/api/private/_wire.py
hash: e8c2215693a5ac8437da9c78234978b3071cc794c976f53576d2153ad7d78bca
symbols:
- pack
- unpack
- send_frame
- read_frame
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _wire.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

通信报文协议：单点定义，服务端与客户端共用同一份。

## 符号

### `pack`（function）— 源码第 23 行
- 职责: 请求报文：route + payload（+ 令牌 + 链路身份）。
- 位置: `ai_new/modules/agent_common/api/private/_wire.py:23`

### `unpack`（function）— 源码第 36 行
- 职责: 请求/应答报文 → dict（结构不对就抛，由调用方归一成协议错误）。
- 位置: `ai_new/modules/agent_common/api/private/_wire.py:36`

### `send_frame`（function）— 源码第 41 行
- 职责: 发一帧：长度前缀 + 报文。
- 位置: `ai_new/modules/agent_common/api/private/_wire.py:41`

### `read_frame`（function）— 源码第 46 行
- 职责: 收一帧；对端提前断开返回 None（错误语义由调用方决定）。
- 位置: `ai_new/modules/agent_common/api/private/_wire.py:46`
