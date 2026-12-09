---
source: ai_new/modules/agent/health/private/_pure.py
hash: c11917f7a12491076048cdd24d5cc22c90689b1929bb0bccb376e544359841aa
symbols:
- live
- ready
- assemble
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-health.md

## 概览

健康纯函数：探针成形、聚合组装。输入都是别人给的快照。

## 符号

### `live`（function）— 源码第 5 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/health/private/_pure.py:5`

### `ready`（function）— 源码第 10 行
- 职责: 就绪判定：把逐项探针结果汇成一个 ok。
- 位置: `ai_new/modules/agent/health/private/_pure.py:10`

### `assemble`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/health/private/_pure.py:23`
