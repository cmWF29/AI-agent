---
source: ai_new/modules/agent_test/private/test_plat.py
hash: d564efc3ea34397d29ede06b337185d756be4cab0778dc60f56ec1291e4c7a74
symbols:
- _wait_path
- _spawn_lock_child
- test_lock_capability_shape
- test_transport_capability_shape
- test_proc_capability_shape
- test_summary_capability_wires_all_facets
- setUp
- test_acquire_release_then_reacquire
- test_reentrant_same_thread_rejected
- test_mutual_exclusion_between_processes
- test_waiter_acquires_after_other_process_release
- test_unix_socket_capability_matches_probe
- test_loopback_listen_connect_roundtrip
- test_addr_file_roundtrip
- test_missing_addr_file_returns_none
- test_install_stop_handler_contract
- setUp
- _spawn_child
- _wait_ready
- test_contended_lock_times_out_then_releases
- test_timeout_does_not_block_forever
- test_listen_connect_peer_matches
- test_unix_tcp_fallback_sidecar_cleaned_on_stop
- test_shm_roundtrip_consistent
- _minimal_ctx
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:31'
---

# test_plat.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

plat 平台适配层靶向单测：锁互斥/重入、传输档位与回退、进程信号能力上报。

## 符号

### `_wait_path`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:24`

### `_spawn_lock_child`（function）— 源码第 33 行
- 职责: 子进程持锁；所有 OS 都走 plat 公共接口。
- 位置: `ai_new/modules/agent_test/private/test_plat.py:33`

### `test_lock_capability_shape`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:53`

### `test_transport_capability_shape`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:64`

### `test_proc_capability_shape`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:71`

### `test_summary_capability_wires_all_facets`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:80`

### `setUp`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:89`

### `test_acquire_release_then_reacquire`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:93`

### `test_reentrant_same_thread_rejected`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:101`

### `test_mutual_exclusion_between_processes`（method）— 源码第 116 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:116`

### `test_waiter_acquires_after_other_process_release`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:131`

### `test_unix_socket_capability_matches_probe`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:146`

### `test_loopback_listen_connect_roundtrip`（method）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:151`

### `test_addr_file_roundtrip`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:164`

### `test_missing_addr_file_returns_none`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:171`

### `test_install_stop_handler_contract`（method）— 源码第 176 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:176`

### `setUp`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:192`

### `_spawn_child`（method）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:197`

### `_wait_ready`（method）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:211`

### `test_contended_lock_times_out_then_releases`（method）— 源码第 219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:219`

### `test_timeout_does_not_block_forever`（method）— 源码第 246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:246`

### `test_listen_connect_peer_matches`（method）— 源码第 256 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:256`

### `test_unix_tcp_fallback_sidecar_cleaned_on_stop`（method）— 源码第 269 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:269`

### `test_shm_roundtrip_consistent`（method）— 源码第 293 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat.py:293`

### `_minimal_ctx`（function）— 源码第 314 行
- 职责: 测试最小 ctx：够 _serve/_transport 转调用与编解码。
- 位置: `ai_new/modules/agent_test/private/test_plat.py:314`
