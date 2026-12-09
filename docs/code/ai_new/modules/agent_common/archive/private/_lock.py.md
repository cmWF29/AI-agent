---
source: ai_new/modules/agent_common/archive/private/_lock.py
hash: a395507e8850bc22222b422012f9beb4dfd454354a9d752c9d635ce25675fc9d
symbols:
- __init__
- __enter__
- __exit__
- lock_capability
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _lock.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

源文件跨进程锁：压缩期间排他持有，避免两个进程压同一文件。

## 符号

### `__init__`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_lock.py:26`

### `__enter__`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_lock.py:32`

### `__exit__`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_lock.py:53`

### `lock_capability`（function）— 源码第 66 行
- 职责: 锁档位上报：进程内锁具备；跨进程 OS 锁按 OS 分支接入，均未在对端验证。
- 位置: `ai_new/modules/agent_common/archive/private/_lock.py:66`
