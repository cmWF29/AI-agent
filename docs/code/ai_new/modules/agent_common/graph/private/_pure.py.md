---
source: ai_new/modules/agent_common/graph/private/_pure.py
hash: 96e15eb706a9c4f12fde22e4716e53b1f7757a49c58e8bab8865699a9e0365f9
symbols:
- _as_list
- _dedupe
- _default_policy
- _gate_item_id
- _gate_item_text
- merge_branch_updates
- step_limit
- _resolve_gate
- gate_reasons
- subprocess_checklist
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-graph.md 尚未写，按 docs/design/README.md 模板补）

## 概览

图模式纯函数：并行分支合并、步数上限语义、门禁拒绝原因、嵌套子流程清单归属。

## 符号

### `_as_list`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:26`

### `_dedupe`（function）— 源码第 34 行
- 职责: 保序去重：可哈希键用 repr 兜底，清单条目 dict 也能区分。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:34`

### `_default_policy`（function）— 源码第 46 行
- 职责: 未声明策略时的默认归并：标量覆盖，列表追加去重（LangGraph 默认 reducer 的本仓库口径）。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:46`

### `_gate_item_id`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:53`

### `_gate_item_text`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:59`

### `merge_branch_updates`（function）— 源码第 65 行
- 职责: 并行分支结果合并（reducer 纯规则）。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:65`

### `step_limit`（function）— 源码第 110 行
- 职责: 步数（递归）上限求值：显式定义到限语义，不含循环本身。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:110`

### `_resolve_gate`（function）— 源码第 138 行
- 职责: 在契约 by_id 里按清单 id 反查状态与原文；查不到就原样回传。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:138`

### `gate_reasons`（function）— 源码第 154 行
- 职责: 门禁拒绝原因归一：forbid 命中 / must 未交齐 → 结构化原因列表。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:154`

### `subprocess_checklist`（function）— 源码第 178 行
- 职责: 嵌套子流程的清单归属与父级汇总。
- 位置: `ai_new/modules/agent_common/graph/private/_pure.py:178`
