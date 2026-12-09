---
source: scripts/perf_http.py
hash: 98ab06376c77245158e39ca889e37c1e2f6c21c68fa8d0b3b3825e5c5a5ba043
symbols:
- reset
- add
- _pct
- as_dict
- __init__
- _open
- close
- call
- rpc
- demand
- login
- create_probe_project
- delete_probe_project
- one_request
- op_name
- run_level
- run_burst
- parse_levels
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T12:16:01'
---

# perf_http.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

黑盒 HTTP 压测：真实网络服务、真实 RPC、真实并发，不走进程内捷径。

## 符号

### `reset`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:54`

### `add`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:61`

### `_pct`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:77`

### `as_dict`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:83`

### `__init__`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:117`

### `_open`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:127`

### `close`（method）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:132`

### `call`（method）— 源码第 137 行
- 职责: 返回 (Sample, parsed); 非 2xx / 非 YAML 对象都记失败。
- 位置: `scripts/perf_http.py:137`

### `rpc`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:165`

### `demand`（function）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:188`

### `login`（function）— 源码第 196 行
- 职责: 优先标准登录；auth 关闭时返回空 token，服务本身按本机开发放行。
- 位置: `scripts/perf_http.py:196`

### `create_probe_project`（function）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:212`

### `delete_probe_project`（function）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:227`

### `one_request`（function）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:242`

### `op_name`（function）— 源码第 262 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:262`

### `run_level`（function）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:271`

### `run_burst`（function）— 源码第 302 行
- 职责: 突发：N 个连接同时放开，每个固定打 M 次，考验收站/排队而不是稳态吞吐。
- 位置: `scripts/perf_http.py:302`

### `parse_levels`（function）— 源码第 335 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:335`

### `main`（function）— 源码第 347 行
- 职责: （无 docstring）
- 位置: `scripts/perf_http.py:347`
