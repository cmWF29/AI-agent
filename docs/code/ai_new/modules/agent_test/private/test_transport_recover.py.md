---
source: ai_new/modules/agent_test/private/test_transport_recover.py
hash: 87f89e256a3bc05c8bfeb6b8fa7f315f37aa28efd51c53c4bf7aaf39bad39b8c
symbols:
- __init__
- exists
- read_text
- own
- __init__
- call
- __init__
- _bindings
- _free_port
- setUp
- _up
- _down
- test_roundtrip_while_up
- setUp
- test_dead_peer_is_an_error_not_empty_success
- test_timeout_is_bounded
- setUp
- test_peer_poweroff_mid_call_raises
- setUp
- _up
- test_same_client_survives_peer_restart
- test_reload_picks_up_new_bindings
- test_direct_survives_peer_gone
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:25'
---

# test_transport_recover.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

通道的断线/重启语义：对端下电、重新拉起、热重载绑定。

## 符号

### `__init__`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:25`

### `exists`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:28`

### `read_text`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:31`

### `own`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:34`

### `__init__`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:39`

### `call`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:42`

### `__init__`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:56`

### `_bindings`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:65`

### `_free_port`（function）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:71`

### `setUp`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:80`

### `_up`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:86`

### `_down`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:93`

### `test_roundtrip_while_up`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:98`

### `setUp`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:107`

### `test_dead_peer_is_an_error_not_empty_success`（method）— 源码第 112 行
- 职责: 对端不存在时不许静默返回空回执——那会让上游把"没送达"记成"已完成"。
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:112`

### `test_timeout_is_bounded`（method）— 源码第 120 行
- 职责: 对端在但不回：必须按 transport_timeout 掐断，不能无限挂。
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:120`

### `setUp`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:144`

### `test_peer_poweroff_mid_call_raises`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:149`

### `setUp`（method）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:168`

### `_up`（method）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:174`

### `test_same_client_survives_peer_restart`（method）— 源码第 181 行
- 职责: 对端重启后，同一个客户端实例的下一次调用必须重新连上，不是抱着旧 socket 超时。
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:181`

### `test_reload_picks_up_new_bindings`（method）— 源码第 195 行
- 职责: 绑定文件被重写（部署换了通道）后 reload 一次即生效，不用重启进程。
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:195`

### `test_direct_survives_peer_gone`（method）— 源码第 206 行
- 职责: 没有对端也要能走直连：单机模式下通道绑定退化为进程内调用。
- 位置: `ai_new/modules/agent_test/private/test_transport_recover.py:206`
