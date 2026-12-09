---
source: ai_new/modules/agent_common/plat/private/_winjob.py
hash: 7b43c6350799d76063c12b917e462eb859b3fc65a6662151ae1419f107c48bd5
symbols:
- __init__
- _kernel32
- __init__
- supported
- assign
- close
- __enter__
- __exit__
- probe
- ready
generated: gen_docs.py v1
updated_at: '2026-11-25T16:32:50'
---

# _winjob.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-plat.md 尚未写，按 docs/design/README.md 模板补）

## 概览

Windows Job Object 进程约束：与 POSIX 强档在 exec 接口层归一。

## 符号

### `__init__`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:29`

### `_kernel32`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:35`

### `__init__`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:88`

### `supported`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:115`

### `assign`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:118`

### `close`（method）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:133`

### `__enter__`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:140`

### `__exit__`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:143`

### `probe`（function）— 源码第 148 行
- 职责: 真起一次短进程并 assign；成功才算支持。结果进程内缓存。
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:148`

### `ready`（function）— 源码第 174 行
- 职责: 强档是否已验证可用；调用方只看这一处，不按 OS 名分支。
- 位置: `ai_new/modules/agent_common/plat/private/_winjob.py:174`
