---
source: ai_new/modules/agent_test/__init__.py
hash: 384e2e24cb52518cc69719b9427d3f2f877bf4f1a78b47bebad42ecb9aa5e8fb
symbols:
- checks
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-__init__.py.md 尚未写，按 docs/design/README.md 模板补）

## 概览

验证模块：和被测系统**同构**，但不是它的一部分。

## 符号

### `checks`（function）— 源码第 26 行
- 职责: 验收清单：agent_test 自己的数据（<模块>/data/checks.json）。
- 位置: `ai_new/modules/agent_test/__init__.py:26`

### `main`（function）— 源码第 39 行
- 职责: 跑验收：python scripts/run_tests.py [--only id]；返回退出码。
- 位置: `ai_new/modules/agent_test/__init__.py:39`
