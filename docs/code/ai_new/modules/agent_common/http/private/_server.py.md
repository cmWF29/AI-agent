---
source: ai_new/modules/agent_common/http/private/_server.py
hash: a5523dcfa1bb482945128b47c509eaeb28c3d59c988f03a6d384188a411785d4
symbols:
- __init__
- process_request_thread
- setup
- start
- _inject_operator
- _make_handler
- _is_loopback
- _biz_status
- _api_name
- _extract_token
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _server.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-http.md

## 概览

HTTP 服务实现：stdlib ThreadingHTTPServer。

## 符号

### `__init__`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/http/private/_server.py:38`

### `process_request_thread`（method）— 源码第 44 行
- 职责: TLS 握手放进工作线程：半开连接只能占住自己，不能卡死整个 accept 队列。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:44`

### `setup`（function）— 源码第 69 行
- 职责: 只建服务、绑端口，不接请求（接请求发生在 start 阶段）。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:69`

### `start`（function）— 源码第 97 行
- 职责: 装配全部完成后由组合根调用：开始接收请求。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:97`

### `_inject_operator`（function）— 源码第 107 行
- 职责: 控制台入口注入操作员身份：**覆盖**客户端自带 caller，绝不 setdefault（R-05）。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:107`

### `_make_handler`（function）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/http/private/_server.py:124`

### `_is_loopback`（function）— 源码第 536 行
- 职责: 监听地址是否只在本机：回环字面量、unix socket、或空（默认 127.0.0.1）。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:536`

### `_biz_status`（function）— 源码第 546 行
- 职责: 业务错误码 → HTTP 状态：请求形状错 4xx，实体不存在 404，其余业务失败 502。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:546`

### `_api_name`（function）— 源码第 564 行
- 职责: 把 /api/<a>/<b>[/...] 折成路由名；形状不对返回空串。RPC 走 /api/rpc/<module>/<fn>。
- 位置: `ai_new/modules/agent_common/http/private/_server.py:564`

### `_extract_token`（function）— 源码第 574 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/http/private/_server.py:574`
