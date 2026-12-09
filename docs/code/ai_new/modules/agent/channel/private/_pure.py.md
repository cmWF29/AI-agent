---
source: ai_new/modules/agent/channel/private/_pure.py
hash: 877ec2467d1d32190e53d0ea93e1dfc80f043aa12bd15f1c45bdbff450ba2081
symbols:
- split
- make
- _int_field
- tail
- since
- channels
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-channel.md

## 概览

频道纯函数：拆行、拼消息、取窗口、算游标。不碰盘、不取时间。

## 符号

### `split`（function）— 源码第 5 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/private/_pure.py:5`

### `make`（function）— 源码第 9 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/private/_pure.py:9`

### `_int_field`（function）— 源码第 22 行
- 职责: 宽松转 int：非数字返回 None 由调用方转结构化 400，不再让 ValueError 变 500。
- 位置: `ai_new/modules/agent/channel/private/_pure.py:22`

### `tail`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/private/_pure.py:32`

### `since`（function）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/private/_pure.py:46`

### `channels`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/private/_pure.py:54`
