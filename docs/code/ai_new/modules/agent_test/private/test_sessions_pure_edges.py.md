---
source: ai_new/modules/agent_test/private/test_sessions_pure_edges.py
hash: fc0369a9533cad3cc01605d0cf250fb13e9a25687e559f568728518387220aa2
symbols:
- test_seed_and_refresh
- test_refresh_stage
- test_refresh_stage_keeps_single_block
- test_inject_assigned
- test_build
- test_machine_brief_and_view
- test_present_screen_gone
- test_machine_apply
- test_members_path_and_wire
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:32'
---

# test_sessions_pure_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

会话纯函数：开局消息、约束/阶段/分派刷新、视图、裁剪、状态机回写与 wire 取文。

## 符号

### `test_seed_and_refresh`（method）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:14`

### `test_refresh_stage`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:28`

### `test_refresh_stage_keeps_single_block`（method）— 源码第 40 行
- 职责: 连续两轮刷新只替换首条 system 里的阶段段，不把旧段叠成多份。
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:40`

### `test_inject_assigned`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:52`

### `test_build`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:70`

### `test_machine_brief_and_view`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:81`

### `test_present_screen_gone`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:94`

### `test_machine_apply`（method）— 源码第 106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:106`

### `test_members_path_and_wire`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_pure_edges.py:115`
