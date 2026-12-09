---
source: ai_new/modules/agent/logs/private/_pure.py
hash: 399978aa9e86e35f1e7f57c2725492511a20bbd0c6d286208eafdf011040b18e
symbols:
- _bad
- entry
- index_upsert
- index_purge
- group
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-logs.md 尚未写，按 docs/design/README.md 模板补）

## 概览

日志模块纯函数：清单条目成形、合并、剔除与归属分组。不碰盘、不取时间。

## 符号

### `_bad`（function）— 源码第 8 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/logs/private/_pure.py:8`

### `entry`（function）— 源码第 12 行
- 职责: 清单条目成形：归属/类型/路径由外部传入，时间由 clock 给。
- 位置: `ai_new/modules/agent/logs/private/_pure.py:12`

### `index_upsert`（function）— 源码第 29 行
- 职责: 旧清单 entries + 新条目 → 按 path 去重合并；已有条目保留 created，刷新 updated/name。
- 位置: `ai_new/modules/agent/logs/private/_pure.py:29`

### `index_purge`（function）— 源码第 50 行
- 职责: 剔除归属前缀或归属字段下的条目；删项目/工单目录、回收会话后清清单用。
- 位置: `ai_new/modules/agent/logs/private/_pure.py:50`

### `group`（function）— 源码第 74 行
- 职责: 清单条目 → 公共/项目/工单三级归属树；纯分组，不读正文。
- 位置: `ai_new/modules/agent/logs/private/_pure.py:74`
