---
source: ai_new/modules/agent_test/private/test_host_probe.py
hash: 0db67761bed7c3ca9f8cdc1782c0944f2e3bea966bc484a3b357f73bf8e28bd3
symbols:
- test_pkg_name_mapping
- test_mem_reads_proc_and_falls_back
- test_win_mem_reads_and_degrades
- test_mem_windows_branch
- test_disk_and_load_degrades
- test_info_env_which_executable
- test_importable_paths
generated: gen_docs.py v1
updated_at: '2026-11-26T09:13:30'
---

# test_host_probe.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

主机读数：真实 /proc 读取 + 各探针失败退化分支。

## 符号

### `test_pkg_name_mapping`（method）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:16`

### `test_mem_reads_proc_and_falls_back`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:22`

### `test_win_mem_reads_and_degrades`（method）— 源码第 46 行
- 职责: Windows 读数分支在任意宿主都可注入验证：成功、API 返回 0、原语异常。
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:46`

### `test_mem_windows_branch`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:64`

### `test_disk_and_load_degrades`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:74`

### `test_info_env_which_executable`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:83`

### `test_importable_paths`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_host_probe.py:96`
