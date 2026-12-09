---
source: ai_new/modules/agent_test/private/test_lock_edges.py
hash: a3346b882e580091737bcea4a32ca9351ff23dfe5f55f83c812c8a6088b38a4f
symbols:
- locking
- flock
- setUp
- test_norm_and_capability
- test_posix_acquire_release
- test_posix_timeout_and_close_errors
- test_nt_branch
- test_release_close_oserror
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:32'
---

# test_lock_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

跨进程排他锁：路径归一、能力上报、POSIX/NT 分支、重入与超时。

## 符号

### `locking`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:22`

### `flock`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:35`

### `setUp`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:40`

### `test_norm_and_capability`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:43`

### `test_posix_acquire_release`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:51`

### `test_posix_timeout_and_close_errors`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:70`

### `test_nt_branch`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:103`

### `test_release_close_oserror`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_lock_edges.py:124`
