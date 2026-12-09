---
source: ai_new/modules/agent/sessions/private/_stats.py
hash: 987d23930fd96a93861534481f190174a5b4dc24046ef8d2e454ffbebc6c9167
symbols:
- wire_stats_p
- _bytes
generated: gen_docs.py v1
updated_at: '2026-12-02T23:15:22'
---

# _stats.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-sessions.md

## 概览

报文统计（只读诊断）：按会话汇总报文指针健康度。T-20261202-0016。

## 符号

### `wire_stats_p`（function）— 源码第 13 行
- 职责: 入参 session_id + rec(会话记录) + docs(ref -> 原文文本)；出参固定六字段（AC2）。
- 位置: `ai_new/modules/agent/sessions/private/_stats.py:13`

### `_bytes`（function）— 源码第 69 行
- 职责: 统一按 UTF-8 字节数计：dict/list 先序列化，字符串直接计。
- 位置: `ai_new/modules/agent/sessions/private/_stats.py:69`
