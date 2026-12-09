---
source: ai_new/modules/agent_test/private/test_serve_edges.py
hash: 975277d193e6d5e1dcb0e4dfc889cabb05526c5e3217842d664a2d64b78c20e4
symbols:
- __init__
- __init__
- yaml_decode
- yaml_encode_flow
- __init__
- call
- __init__
- setUp
- test_stop_and_kinds
- test_start_all_channels
- test_handle
- test_start_and_bind_failures
- test_serve_one
- test_start_shm
- test_shm_resp_success
- test_accept_timeout_and_stop
- test_accept_timeout_then_stop
- test_shm_lock_failures
generated: gen_docs.py v1
updated_at: '2026-11-26T00:04:27'
---

# test_serve_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 服务端：报文鉴权/解码、监听失败、accept 轮询、shm 锁失败与通道集合。

## 符号

### `__init__`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:21`

### `__init__`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:27`

### `yaml_decode`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:31`

### `yaml_encode_flow`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:36`

### `__init__`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:41`

### `call`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:44`

### `__init__`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:54`

### `setUp`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:61`

### `test_stop_and_kinds`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:65`

### `test_start_all_channels`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:79`

### `test_handle`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:92`

### `test_start_and_bind_failures`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:108`

### `test_serve_one`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:137`

### `test_start_shm`（method）— 源码第 160 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:160`

### `test_shm_resp_success`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:171`

### `test_accept_timeout_and_stop`（method）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:191`

### `test_accept_timeout_then_stop`（method）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:222`

### `test_shm_lock_failures`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_serve_edges.py:257`
