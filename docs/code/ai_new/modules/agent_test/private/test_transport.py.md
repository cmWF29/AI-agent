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
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

通信抽象：通道（直连 / 本地 socket / 网络 socket / 共享内存）+ 绑定编译。

## 符号

### `__init__`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:23`

### `json_read`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:26`

### `exists`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:29`

### `read_text`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:32`

### `own`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:36`

### `__init__`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:43`

### `call`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:47`

### `__init__`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:62`

### `_free_port`（function）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:70`

### `test_compile_transport_writes_binding_file`（method）— 源码第 79 行
- 职责: 编译是 api 模块的能力：给 ctx 就能产出绑定文件，不需要根目录脚本。
- 位置: `ai_new/modules/agent_test/private/test_transport.py:79`

### `test_is_deterministic`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:89`

### `test_default_is_direct_without_deploy_file`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:94`

### `test_deploy_binds_modules_to_channels`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:97`

### `test_rejects_unknown_module_and_bad_channel`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:115`

### `test_channel_without_listen_is_loud`（method）— 源码第 125 行
- 职责: 绑了跨进程通道却没给监听入口：编译就报错，不许静默退回直连。
- 位置: `ai_new/modules/agent_test/private/test_transport.py:125`

### `test_direct_by_default`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:137`

### `test_notify_on_direct_runs_and_returns_ack`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:143`

### `test_unix_socket_roundtrip`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:152`

### `test_unix_socket_carries_trace`（method）— 源码第 170 行
- 职责: 跨进程通道不能断链：客户端当前 trace 随报文进服务端并 attach。
- 位置: `ai_new/modules/agent_test/private/test_transport.py:170`

### `test_tcp_socket_roundtrip`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:194`

### `test_shared_memory_roundtrip`（method）— 源码第 210 行
- 职责: 共享内存信箱：请求/应答两个 mmap 文件 + flock，不走 socket。
- 位置: `ai_new/modules/agent_test/private/test_transport.py:210`

### `test_notify_over_socket_does_not_wait_for_reply`（method）— 源码第 229 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:229`

### `test_remote_error_is_raised_verbatim`（method）— 源码第 251 行
- 职责: 远端拒绝（缺字段/不识路由）不打成假成功：原样带 code 回来。
- 位置: `ai_new/modules/agent_test/private/test_transport.py:251`

### `test_missing_listen_is_loud`（method）— 源码第 270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:270`

### `test_unknown_channel_is_loud`（method）— 源码第 276 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:276`

### `test_route_level_binding_overrides_module`（method）— 源码第 285 行
- 职责: 单条能力可以单独换通道：模块级 module.* 之上再用 routes 精确覆盖。
- 位置: `ai_new/modules/agent_test/private/test_transport.py:285`

### `test_flow_frame_is_single_line_and_roundtrips`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:311`

### `test_long_json_text_roundtrips`（method）— 源码第 318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport.py:318`
