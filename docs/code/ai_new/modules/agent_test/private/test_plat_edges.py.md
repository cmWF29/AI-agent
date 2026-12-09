---
source: ai_new/modules/agent_test/private/test_plat_edges.py
hash: 60d35bbfd234fcd7f0c53b281e9dc716d7037875adc342d330fa40dc0662aeca
symbols:
- __init__
- bind
- listen
- settimeout
- setsockopt
- getsockname
- connect
- accept
- close
- test_setup_mounts_ctx_plat_and_registers
- setUp
- test_probe_true_and_cleanup_errors_swallowed
- test_probe_false_when_connect_fails
- test_retry_exhausted_raises_with_detail
- test_addr_file_roundtrip_and_bad_content
- test_connect_loopback_sets_timeout
- test_posix_signal_install_and_restore
- test_posix_install_failure_collected
- test_windows_branch_installs_sigint_only
- test_windows_branch_sigint_failure
- test_supports_fork
generated: gen_docs.py v1
updated_at: '2026-11-26T10:31:00'
---

# test_plat_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

平台适配层边角：能力汇总挂载、UNIX 探测收尾、loopback 重试、连接文件、信号安装。

## 符号

### `__init__`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:22`

### `bind`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:28`

### `listen`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:31`

### `settimeout`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:34`

### `setsockopt`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:37`

### `getsockname`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:40`

### `connect`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:43`

### `accept`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:46`

### `close`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:49`

### `test_setup_mounts_ctx_plat_and_registers`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:56`

### `setUp`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:75`

### `test_probe_true_and_cleanup_errors_swallowed`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:78`

### `test_probe_false_when_connect_fails`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:93`

### `test_retry_exhausted_raises_with_detail`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:105`

### `test_addr_file_roundtrip_and_bad_content`（method）— 源码第 121 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:121`

### `test_connect_loopback_sets_timeout`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:131`

### `test_posix_signal_install_and_restore`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:143`

### `test_posix_install_failure_collected`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:154`

### `test_windows_branch_installs_sigint_only`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:161`

### `test_windows_branch_sigint_failure`（method）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:172`

### `test_supports_fork`（method）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_plat_edges.py:179`
