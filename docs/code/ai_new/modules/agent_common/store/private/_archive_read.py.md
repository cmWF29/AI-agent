---
source: ai_new/modules/agent_common/store/private/_archive_read.py
hash: 55b4214331f390325d861606b7db59a467412df7cb39a4cda84b3e48fda01b0b
symbols:
- read_bytes_resolved
- read_text_resolved
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _archive_read.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

透明读出口：原文在就读原文；原文不在则按索引读压缩流。

## 符号

### `read_bytes_resolved`（function）— 源码第 13 行
- 职责: 读字节：原文缺失时回落到压缩流；不存在返回 None。
- 位置: `ai_new/modules/agent_common/store/private/_archive_read.py:13`

### `read_text_resolved`（function）— 源码第 27 行
- 职责: 读文本：解压后按 utf-8 解码（替换坏字节）；不存在返回 None。
- 位置: `ai_new/modules/agent_common/store/private/_archive_read.py:27`
