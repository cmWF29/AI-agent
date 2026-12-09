---
source: ai_new/modules/agent_test/private/test_boot_edges.py
hash: 8b853c93d145f98540eae6e7944ba99a5eeccf239744faa208f35178e5f32d47
symbols:
- __init__
- setup
- start
- __init__
- test_profile_and_demands
- test_plan
- test_build
- test_main_compile_and_fail
- test_await_serve
- test_forms_and_default
- test_invalid_values_rejected
- _ctx
- test_banner_has_four_facts_and_module_list
- test_banner_survives_config_errors
generated: gen_docs.py v1
updated_at: '2026-11-26T00:21:04'
---

# test_boot_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

组合根：profile/demands 路径、DAG 装配两段、cycle 拒绝、编译绑定与常驻收尾。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:15`

### `setup`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:19`

### `start`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:22`

### `__init__`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:27`

### `test_profile_and_demands`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:32`

### `test_plan`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:41`

### `test_build`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:48`

### `test_main_compile_and_fail`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:89`

### `test_await_serve`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:105`

### `test_forms_and_default`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:134`

### `test_invalid_values_rejected`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:139`

### `_ctx`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:148`

### `test_banner_has_four_facts_and_module_list`（method）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:156`

### `test_banner_survives_config_errors`（method）— 源码第 166 行
- 职责: 配置读不到也得把能说的说出来：横幅是观测，不允许反过来掀翻启动。
- 位置: `ai_new/modules/agent_test/private/test_boot_edges.py:166`
