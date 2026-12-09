---
source: ai_new/modules/agent/todos/__init__.py
hash: 9ef643a386f0800279e3f47ef7277bc99037b093c8c690e5c13ec77720c3acbe
symbols:
- _limit
- _msg_tpl
- setup
- _route_apply
- _route_context
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-todos.md 尚未写，按 docs/design/README.md 模板补）

## 概览

待办模块：模型自生成的 todolist，增删查改只走 todo 工具；状态存会话快照。

## 符号

### `_limit`（function）— 源码第 10 行
- 职责: 待办上限只有一处来源：配置；读不到就按 0 处理（等于不收新条目），不在这里写死。
- 位置: `ai_new/modules/agent/todos/__init__.py:10`

### `_msg_tpl`（function）— 源码第 16 行
- 职责: 消息模板表：待办模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/todos/__init__.py:16`

### `setup`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/todos/__init__.py:23`

### `_route_apply`（function）— 源码第 47 行
- 职责: 待办动作：当前表 + 本次参数 → 新表；有改动才回会话补丁，由会话快照一并落盘。
- 位置: `ai_new/modules/agent/todos/__init__.py:47`

### `_route_context`（function）— 源码第 62 行
- 职责: 待办上下文：拼成 system 消息；空表回 None 让编排跳过。
- 位置: `ai_new/modules/agent/todos/__init__.py:62`
