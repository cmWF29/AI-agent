---
source: ai_new/modules/agent_test/private/test_boot_graph.py
hash: 3711d803e14fdee99bbece42da42c02fc0634c962a8acdc60451fa5c0017bdd7
symbols:
- module_path
- module_dirs
- test_plan_covers_every_module_except_root
- test_order_respects_every_edge
- test_plan_is_deterministic
- test_http_serves_only_in_start_phase
- test_no_undeclared_ctx_surface
- test_no_private_state_on_ctx
- test_no_assembly_labels
- test_demands_are_closed_over_hook_points
- test_cycle_is_detected
- test_every_provided_surface_is_wired
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# test_boot_graph.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

装配图验收：扫描出的 DAG 必须无环、可复现、覆盖全部模块、面都真的接上。

## 符号

### `module_path`（function）— 源码第 24 行
- 职责: 模块目录（组下面一层）；这里不猜布局，按名字搜。
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:24`

### `module_dirs`（function）— 源码第 33 行
- 职责: 运行时模块（按 data/profiles.json 的 agent 剖面读，不维护第二份名单）。
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:33`

### `test_plan_covers_every_module_except_root`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:48`

### `test_order_respects_every_edge`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:56`

### `test_plan_is_deterministic`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:64`

### `test_http_serves_only_in_start_phase`（method）— 源码第 67 行
- 职责: 监听不在 setup 里发生：http.setup 只绑端口，http.start 才 serve_forever。
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:67`

### `test_no_undeclared_ctx_surface`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:80`

### `test_no_private_state_on_ctx`（method）— 源码第 87 行
- 职责: 模块私有状态必须放模块自己的 private/_state.py，不许往 ctx 上挂 ctx._xxx。
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:87`

### `test_no_assembly_labels`（method）— 源码第 92 行
- 职责: 装配关系不许用模块级标签声明：谁提供 ctx.X 由赋值动作本身说明。
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:92`

### `test_demands_are_closed_over_hook_points`（method）— 源码第 107 行
- 职责: 需求层闭合：点、触发、需求三者互相证明，没有"留了不用的点"。
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:107`

### `test_cycle_is_detected`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:128`

### `test_every_provided_surface_is_wired`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_graph.py:144`
