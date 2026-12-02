---
source: ai_new/modules/agent/sessions/private/_stats.py
hash: 7fe3616d411c9cbcd5aca385d30730d634d39c4764e7157c10edcbc64081fa44
symbols:
- wire_stats_p
- _bytes
generated: gen_docs.py v1
updated_at: '2026-12-02T23:15:22'
---

# _stats.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

报文统计（只读诊断）：按会话汇总报文指针健康度。T-20261202-0016。

## 符号

### `wire_stats_p`（function）
- 职责: 入参 session_id + rec(会话记录) + docs(ref -> 原文文本)；出参固定六字段（AC2）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_bytes`（function）
- 职责: 统一按 UTF-8 字节数计：dict/list 先序列化，字符串直接计。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
