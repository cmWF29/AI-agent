---
source: ai_new/modules/agent_common/hooks/__init__.py
hash: c30b315108db5c877129414ac9eb62dcf6fa897908da4a054c7cef5ea2b83ca7
symbols:
- setup
- point
- emit
- points
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-hooks.md 尚未写，按 docs/design/README.md 模板补）

## 概览

钩子机制模块：模块预留扩展点，负责"什么时候"；至于"谁来做"不归它管。

## 符号

### `setup`（function）— 源码第 22 行
- 职责: 装配入口：装填 ctx.hooks；派发能力来自需求引擎（这行就是依赖）。
- 位置: `ai_new/modules/agent_common/hooks/__init__.py:22`

### `point`（function）— 源码第 33 行
- 职责: 声明本模块预留的 hook 点（名字必须带本模块前缀）。
- 位置: `ai_new/modules/agent_common/hooks/__init__.py:33`

### `emit`（function）— 源码第 41 行
- 职责: 触发 hook 点：交给需求层派发，返回每条投递的结果。
- 位置: `ai_new/modules/agent_common/hooks/__init__.py:41`

### `points`（function）— 源码第 46 行
- 职责: 已声明的 hook 点（供可见性/测试）。
- 位置: `ai_new/modules/agent_common/hooks/__init__.py:46`
