---
source: ai_new/modules/agent_test/private/test_transport.py
hash: efc0c37597b45b9554fd9bd79f780db98f37780532eef35db25ba71218ae9641
symbols:
- __init__
- json_read
- exists
- read_text
- own
- __init__
- call
- __init__
- _free_port
- test_compile_transport_writes_binding_file
- test_is_deterministic
- test_default_is_direct_without_deploy_file
- test_deploy_binds_modules_to_channels
- test_rejects_unknown_module_and_bad_channel
- test_channel_without_listen_is_loud
- test_direct_by_default
- test_notify_on_direct_runs_and_returns_ack
- test_unix_socket_roundtrip
- test_unix_socket_carries_trace
- test_tcp_socket_roundtrip
- test_shared_memory_roundtrip
- test_notify_over_socket_does_not_wait_for_reply
- test_remote_error_is_raised_verbatim
- test_missing_listen_is_loud
- test_unknown_channel_is_loud
- test_route_level_binding_overrides_module
- test_flow_frame_is_single_line_and_roundtrips
- test_long_json_text_roundtrips
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_transport.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

通信抽象：通道（直连 / 本地 socket / 网络 socket / 共享内存）+ 绑定编译。

## 符号

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `json_read`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `exists`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `read_text`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `own`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `call`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_free_port`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compile_transport_writes_binding_file`（method）
- 职责: 编译是 api 模块的能力：给 ctx 就能产出绑定文件，不需要根目录脚本。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_is_deterministic`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_default_is_direct_without_deploy_file`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_deploy_binds_modules_to_channels`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_rejects_unknown_module_and_bad_channel`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_channel_without_listen_is_loud`（method）
- 职责: 绑了跨进程通道却没给监听入口：编译就报错，不许静默退回直连。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_direct_by_default`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_notify_on_direct_runs_and_returns_ack`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_unix_socket_roundtrip`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_unix_socket_carries_trace`（method）
- 职责: 跨进程通道不能断链：客户端当前 trace 随报文进服务端并 attach。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tcp_socket_roundtrip`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_shared_memory_roundtrip`（method）
- 职责: 共享内存信箱：请求/应答两个 mmap 文件 + flock，不走 socket。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_notify_over_socket_does_not_wait_for_reply`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_remote_error_is_raised_verbatim`（method）
- 职责: 远端拒绝（缺字段/不识路由）不打成假成功：原样带 code 回来。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_missing_listen_is_loud`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_unknown_channel_is_loud`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_route_level_binding_overrides_module`（method）
- 职责: 单条能力可以单独换通道：模块级 module.* 之上再用 routes 精确覆盖。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_flow_frame_is_single_line_and_roundtrips`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_long_json_text_roundtrips`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
