---
source: ai_new/modules/agent_common/store/private/_xlock.py
hash: 0d0d3767b0db346ee27e9b11d0bab3e98bd5da76c54b570c94db0488bd3d63d6
symbols:
- lock_file
- capability
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _xlock.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

跨进程项目锁：原语收口到 plat 平台适配层（POSIX flock / Windows msvcrt）。

## 符号

### `lock_file`（function）— 源码第 13 行
- 职责: 按路径打开锁文件并返回跨进程锁上下文管理器。
- 位置: `ai_new/modules/agent_common/store/private/_xlock.py:13`

### `capability`（function）— 源码第 21 行
- 职责: 锁档位上报：跨进程锁机制入口与本机验证状态。
- 位置: `ai_new/modules/agent_common/store/private/_xlock.py:21`
