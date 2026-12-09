---
source: ai_new/modules/agent/channel/__init__.py
hash: 1d6e3d807b70c3c70ad1237b2497b5efc783a048d1848a60f5c322abcf49f5e4
symbols:
- setup
- _cfg_paths
- _read_rows
- _route_post
- _route_read_since
- _route_read_tail
- _msg_tpl
- _route_reply
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-channel.md

## 概览

频道模块：消息的纯计算（拼、取窗、算游标）。读写与通知在 channel-* 需求里。

## 符号

### `setup`（function）— 源码第 7 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/__init__.py:7`

### `_cfg_paths`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/__init__.py:34`

### `_read_rows`（function）— 源码第 39 行
- 职责: 读整频道并逐行解码：外层只有一次顺序读，逐行解码是能力内部的事。
- 位置: `ai_new/modules/agent/channel/__init__.py:39`

### `_route_post`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/__init__.py:54`

### `_route_read_since`（function）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/__init__.py:103`

### `_route_read_tail`（function）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/channel/__init__.py:110`

### `_msg_tpl`（function）— 源码第 127 行
- 职责: 消息模板表：频道模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/channel/__init__.py:127`

### `_route_reply`（function）— 源码第 134 行
- 职责: 网页回复闭环：只回复用户消息，取历史、跑对话编排、把结果写回同一频道。
- 位置: `ai_new/modules/agent/channel/__init__.py:134`
