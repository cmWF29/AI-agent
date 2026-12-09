---
source: ai_new/modules/agent_test/private/test_demand_lifecycle.py
hash: 99679d6f49db1b7a0b16996ff273dede0de5e8eb1b2fa73a21ada9dfa5e105e7
symbols:
- _gate
- _root
- test_unfinished_entry_is_rejected
- test_event_without_consumer_is_rejected
- test_queue_semantics_cannot_be_declared_inline
- test_declared_event_and_consumer_pass
generated: gen_docs.py v1
updated_at: '2026-11-27T11:01:17'
---

# test_demand_lifecycle.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求生命周期门禁自测：入口写需求没有收口、异步交接没有消费者都必须报红。

## 符号

### `_gate`（function）— 源码第 12 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_lifecycle.py:12`

### `_root`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_lifecycle.py:21`

### `test_unfinished_entry_is_rejected`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_lifecycle.py:35`

### `test_event_without_consumer_is_rejected`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_lifecycle.py:47`

### `test_queue_semantics_cannot_be_declared_inline`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_lifecycle.py:60`

### `test_declared_event_and_consumer_pass`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_lifecycle.py:72`
