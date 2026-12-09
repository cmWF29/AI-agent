---
source: ai_new/modules/agent_common/store/private/_revision.py
hash: e777440b7c62705df174b19814a2c00760c3d8a6bfd2a1596940822c25d5d4da
symbols:
- token_int
- init_meta
- check
- bump
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _revision.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

文档修订版本元数据：纯函数，不读盘、不取时间、不调服务。

## 符号

### `token_int`（function）— 源码第 9 行
- 职责: 令牌归一为整数；空/非数字按 0 处理。
- 位置: `ai_new/modules/agent_common/store/private/_revision.py:9`

### `init_meta`（function）— 源码第 17 行
- 职责: 新建文档元数据：版本从 1 起，首条历史即初始版本。
- 位置: `ai_new/modules/agent_common/store/private/_revision.py:17`

### `check`（function）— 源码第 26 行
- 职责: 写前版本校验：客户端令牌必须等于当前版本。
- 位置: `ai_new/modules/agent_common/store/private/_revision.py:26`

### `bump`（function）— 源码第 39 行
- 职责: 版本 +1 并追加一条历史；历史只留最近 ``keep`` 条。forced 标记显式覆盖。
- 位置: `ai_new/modules/agent_common/store/private/_revision.py:39`
