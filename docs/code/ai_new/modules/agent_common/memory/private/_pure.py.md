---
source: ai_new/modules/agent_common/memory/private/_pure.py
hash: 07c608f59469fbdfaf4daede6045a08aa5f080e8dd085ad27141d91de91ba578
symbols:
- empty
- _text
- _source
- _items
- normalize
- _dedupe
- render
- chunk
generated: gen_docs.py v1
updated_at: '2026-12-04T02:36:51'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-memory.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工作记忆：逐轮语义压缩的结构化契约。

## 符号

### `empty`（function）— 源码第 12 行
- 职责: 空工作记忆；时间由调用方给，纯函数不取时钟。
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:12`

### `_text`（function）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:20`

### `_source`（function）— 源码第 28 行
- 职责: 来源定型：字符串原样；dict 只留可复核字段，避免把隐藏载荷带进提示词。
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:28`

### `_items`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:41`

### `normalize`（function）— 源码第 60 行
- 职责: 把模型输出钉死到契约：只收已知列表，空值丢弃，来源保留可复核字段。
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:60`

### `_dedupe`（function）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:77`

### `render`（function）— 源码第 92 行
- 职责: 渲染成角色可读的“工作记忆”；不叫摘要，不暴露压缩者。
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:92`

### `chunk`（function）— 源码第 136 行
- 职责: 按字符预算切轮次，仅切消息边界，不丢消息；用于压缩者分块而非截断事实。
- 位置: `ai_new/modules/agent_common/memory/private/_pure.py:136`
