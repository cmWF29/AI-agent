---
source: ai_new/modules/agent_common/http/private/_server.py
hash: f31034dfb0a8fa9f77520a46b1e023a32d16cfced825d6742f4dcd356b029d3f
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

HTTP 服务实现：stdlib ThreadingHTTPServer。

## 符号

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `process_request_thread`（method）
- 职责: TLS 握手放进工作线程：半开连接只能占住自己，不能卡死整个 accept 队列。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `setup`（function）
- 职责: 只建服务、绑端口，不接请求（接请求发生在 start 阶段）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `start`（function）
- 职责: 装配全部完成后由组合根调用：开始接收请求。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_inject_operator`（function）
- 职责: 控制台入口注入操作员身份：**覆盖**客户端自带 caller，绝不 setdefault（R-05）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_make_handler`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_is_loopback`（function）
- 职责: 监听地址是否只在本机：回环字面量、unix socket、或空（默认 127.0.0.1）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_biz_status`（function）
- 职责: 业务错误码 → HTTP 状态：请求形状错 4xx，实体不存在 404，其余业务失败 502。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_api_name`（function）
- 职责: 把 /api/<a>/<b>[/...] 折成路由名；形状不对返回空串。RPC 走 /api/rpc/<module>/<fn>。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_extract_token`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
