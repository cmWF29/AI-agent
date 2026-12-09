---
source: ai_new/modules/agent_test/private/test_decompose_routes.py
hash: c59dc1851c7eaf96c1e5540831ef7f2e7b87d64fda7abbbede0a4ac25183a79f
symbols:
- __init__
- has
- register
- __init__
- dir
- remove
- __init__
- register
- own_storage
- call
- acall
- setUp
- test_setup_env_and_tools
- test_fetch_and_pip_tools
- test_inspect_paths
- test_deps_install
- test_register_guards_and_success
- test_status_and_install
- test_run_short_circuits_and_success
generated: gen_docs.py v1
updated_at: '2026-11-25T23:05:41'
---

# test_decompose_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

decompose 路由闭环：预检、隔离装依赖、登记守卫、状态与 run 短路。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:15`

### `has`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:19`

### `register`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:22`

### `__init__`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:28`

### `dir`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:32`

### `remove`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:36`

### `__init__`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:43`

### `register`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:57`

### `own_storage`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:60`

### `call`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:63`

### `acall`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:103`

### `setUp`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:115`

### `test_setup_env_and_tools`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:124`

### `test_fetch_and_pip_tools`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:147`

### `test_inspect_paths`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:162`

### `test_deps_install`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:196`

### `test_register_guards_and_success`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:220`

### `test_status_and_install`（method）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:249`

### `test_run_short_circuits_and_success`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_decompose_routes.py:271`
