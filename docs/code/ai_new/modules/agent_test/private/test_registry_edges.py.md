---
source: ai_new/modules/agent_test/private/test_registry_edges.py
hash: be8575e3b144b0b127cfb86570a7fdc56bacc557f36645e2e9f76a0058415d01
symbols:
- __init__
- __init__
- exists
- read_text
- __init__
- own
- exists
- __init__
- own
- __init__
- yaml_decode
- __init__
- kind_for
- send
- notify
- __init__
- module
- setUp
- test_cfg_and_loop_and_adapt
- test_register_and_substitute
- test_routes_and_contracts
- test_check
- test_group_implicit_and_internal_calls
- test_authorize
- test_spans_and_scoped
- test_trace_id_bubbles_to_callers
- test_async_scoped
- test_call_paths
- test_acall_and_notify
- _async_fn
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:32'
---

# test_registry_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 注册表：注册/替换、契约校验、调用方授权、span、同步/异步/单向通道。

## 符号

### `__init__`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:18`

### `__init__`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:25`

### `exists`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:28`

### `read_text`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:31`

### `__init__`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:36`

### `own`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:39`

### `exists`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:44`

### `__init__`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:49`

### `own`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:52`

### `__init__`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:59`

### `yaml_decode`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:63`

### `__init__`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:70`

### `kind_for`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:76`

### `send`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:79`

### `notify`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:86`

### `__init__`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:92`

### `module`（function）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:100`

### `setUp`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:105`

### `test_cfg_and_loop_and_adapt`（method）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:110`

### `test_register_and_substitute`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:139`

### `test_routes_and_contracts`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:152`

### `test_check`（method）— 源码第 176 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:176`

### `test_group_implicit_and_internal_calls`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:194`

### `test_authorize`（method）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:222`

### `test_spans_and_scoped`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:242`

### `test_trace_id_bubbles_to_callers`（method）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:274`

### `test_async_scoped`（method）— 源码第 284 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:284`

### `test_call_paths`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:306`

### `test_acall_and_notify`（method）— 源码第 320 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:320`

### `_async_fn`（method）— 源码第 338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_registry_edges.py:338`
