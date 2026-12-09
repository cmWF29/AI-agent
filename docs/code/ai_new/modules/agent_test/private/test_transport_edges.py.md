---
source: ai_new/modules/agent_test/private/test_transport_edges.py
hash: fd4bf69a50a869c030ba5377c78f1956d1cdb60360b23db8c24a329d7eac545c
symbols:
- __init__
- __init__
- exists
- read_text
- __init__
- own
- __init__
- yaml_decode
- yaml_encode_flow
- __init__
- __init__
- settimeout
- connect
- close
- setUp
- test_bindings_and_kind
- test_pack_unpack_roundtrip
- test_send_dispatch
- test_unix
- test_tcp
- test_shm
- test_shm_concurrent_callers_do_not_overwrite
- test_seq
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:33'
---

# test_transport_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 传输：绑定解析、报文封装、四通道派发与故障分支。

## 符号

### `__init__`（method）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:20`

### `__init__`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:27`

### `exists`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:30`

### `read_text`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:33`

### `__init__`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:38`

### `own`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:41`

### `__init__`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:46`

### `yaml_decode`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:49`

### `yaml_encode_flow`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:52`

### `__init__`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:57`

### `__init__`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:65`

### `settimeout`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:70`

### `connect`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:73`

### `close`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:76`

### `setUp`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:81`

### `test_bindings_and_kind`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:85`

### `test_pack_unpack_roundtrip`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:111`

### `test_send_dispatch`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:145`

### `test_unix`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:161`

### `test_tcp`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:192`

### `test_shm`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:208`

### `test_shm_concurrent_callers_do_not_overwrite`（method）— 源码第 266 行
- 职责: 单槽信箱并发两方：整段独占后两个请求都能拿到自己的应答（R-11）。
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:266`

### `test_seq`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_edges.py:323`
