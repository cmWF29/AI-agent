---
source: ai_new/modules/agent/todos/private/_pure.py
hash: 3903f1fad8d18975e4e5b0b78683cfa0914ac155596f35a85496c30da4dc0184
symbols:
- _status
- _item
- _norm
- _next_id
- counts
- apply_ops
- brief
- context
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-todos.md 尚未写，按 docs/design/README.md 模板补）

## 概览

待办纯函数：会话内 todo 的增删查改成形，不碰盘、不取时钟。

## 符号

### `_status`（function）— 源码第 10 行
- 职责: 状态归一：模型可能给中文或近义词，落到三态之一；认不出按 pending。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:10`

### `_item`（function）— 源码第 16 行
- 职责: 单条待办成形：id 缺省按序位补，status 归一，text 去空白。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:16`

### `_norm`（function）— 源码第 28 行
- 职责: 整表归一：逐条成形、按序位补号、去重 id、截到上限。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:28`

### `_next_id`（function）— 源码第 54 行
- 职责: 新条 id：在已有 t<N> 里取最大号顺延，避免与手填 id 撞车。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:54`

### `counts`（function）— 源码第 64 行
- 职责: 按状态计数，视图与提示都用同一套口径。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:64`

### `apply_ops`（function）— 源码第 75 行
- 职责: 待办动作成形：list/add/update/remove/clear/replace，回新表与是否有改动。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:75`

### `brief`（function）— 源码第 141 行
- 职责: 视图摘要：条数与当前进行项，用来在群聊头部显示一行待办。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:141`

### `context`（function）— 源码第 153 行
- 职责: 上下文段：把当前待办拼成一条 system 消息，模型每轮看得到自己的计划。
- 位置: `ai_new/modules/agent/todos/private/_pure.py:153`
