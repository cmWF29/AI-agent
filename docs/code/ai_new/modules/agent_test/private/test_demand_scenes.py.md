---
source: ai_new/modules/agent_test/private/test_demand_scenes.py
hash: 5c0f9bfa51e7ce79a8e1378fbe7e82cc60c5e6831b0a7430829d434e4af69b20
symbols:
- _bad_input
- _bad_event
- _fire
- test_every_demand_survives_bad_input
- test_every_demand_is_deterministic_under_parallel_runs
- test_every_demand_behaves_identically_after_engine_rebuild
- test_cases_are_readable_for_every_demand
generated: gen_docs.py v1
updated_at: '2026-12-09T22:46:04'
---

# test_demand_scenes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

每条需求的场景级回归：坏输入、并发一致、重启一致。

## 符号

### `_bad_input`（function）— 源码第 30 行
- 职责: 按需求自己的 given.input 造坏输入：原有键改成怪类型，再塞未知键。
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:30`

### `_bad_event`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:41`

### `_fire`（function）— 源码第 51 行
- 职责: 按需求类型真投一次；返回 (fired_routes, results)。
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:51`

### `test_every_demand_survives_bad_input`（method）— 源码第 66 行
- 职责: 每条需求都喂一遍坏输入：结构化拒绝可以，代码级异常不行。
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:66`

### `test_every_demand_is_deterministic_under_parallel_runs`（method）— 源码第 87 行
- 职责: 同一需求并发跑四份：四份调用序列必须一致（不许有共享可变状态）。
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:87`

### `test_every_demand_behaves_identically_after_engine_rebuild`（method）— 源码第 112 行
- 职责: 全新引擎重跑同一事件：调用序列必须一致（行为不许依赖进程内残留）。
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:112`

### `test_cases_are_readable_for_every_demand`（method）— 源码第 123 行
- 职责: 每条需求至少有一组 given/calls 可执行：没有可执行声明的需求等于没承诺。
- 位置: `ai_new/modules/agent_test/private/test_demand_scenes.py:123`
