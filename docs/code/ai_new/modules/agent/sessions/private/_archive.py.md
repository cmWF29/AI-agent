---
source: ai_new/modules/agent/sessions/private/_archive.py
hash: d7ae49a3def9e3f840dd0e566d950c120762944880c006859c6a65b81729157b
symbols:
- archive_path
- _weight
- archive_split
- archive_merge
- wire_strip
- archive_hits
generated: gen_docs.py v1
updated_at: '2026-12-06T20:52:38'
---

# _archive.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-sessions.md

## 概览

会话归档纯函数：活跃段/冷存档切分、合并回读、内联报文瘦身、冷段检索。

## 符号

### `archive_path`（function）— 源码第 10 行
- 职责: 冷存档落盘路径：模板由调用方给出，本函数只填 id/seq。
- 位置: `ai_new/modules/agent/sessions/private/_archive.py:10`

### `_weight`（function）— 源码第 24 行
- 职责: 一条消息的体量：正文 + 工具调用参数。报文指针已不含正文，不再单独计。
- 位置: `ai_new/modules/agent/sessions/private/_archive.py:24`

### `archive_split`（function）— 源码第 31 行
- 职责: 按条数上限与字节上限切分：最近消息留活跃段，更早的整段移入冷存档。
- 位置: `ai_new/modules/agent/sessions/private/_archive.py:31`

### `archive_merge`（function）— 源码第 86 行
- 职责: 回读：按 seq 升序把冷段拼回活跃段，得到完整消息序列。
- 位置: `ai_new/modules/agent/sessions/private/_archive.py:86`

### `wire_strip`（function）— 源码第 105 行
- 职责: 内联报文瘦身：把消息里的 request/response 正文换成指针摘要。
- 位置: `ai_new/modules/agent/sessions/private/_archive.py:105`

### `archive_hits`（function）— 源码第 135 行
- 职责: 冷段关键词检索：返回与 session_recall 同形的命中片段。
- 位置: `ai_new/modules/agent/sessions/private/_archive.py:135`
