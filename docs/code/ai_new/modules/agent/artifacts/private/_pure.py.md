---
source: ai_new/modules/agent/artifacts/private/_pure.py
hash: 536634abd99c673c686c70b9929e3434df1183aec27eadcc325df0e1e4e00e7f
symbols:
- _bad
- base
- rel
- written
- viewed
- hidden
- screen
- statsp
- classify
- entry
- index_upsert
- index_purge
- group
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-artifacts.md 尚未写，按 docs/design/README.md 模板补）

## 概览

交付件纯函数：分层前缀、越界防护、读取成形。不碰盘。

## 符号

### `_bad`（function）— 源码第 5 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:5`

### `base`（function）— 源码第 9 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:9`

### `rel`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:31`

### `written`（function）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:42`

### `viewed`（function）— 源码第 46 行
- 职责: 读取视图：可按字符分页，长文让调用方 offset/limit 分页核验。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:46`

### `hidden`（function）— 源码第 68 行
- 职责: 运行时内部件（任意 `.` 开头的路径段）不进清单：锁、临时件、缓存都不是交付件。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:68`

### `screen`（function）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:74`

### `statsp`（function）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:91`

### `classify`（function）— 源码第 100 行
- 职责: 校验文档类型与来源枚举；缺省 doc_kind=artifact、source=llm。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:100`

### `entry`（function）— 源码第 117 行
- 职责: 清单条目成形：文档恒 category=document。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:117`

### `index_upsert`（function）— 源码第 133 行
- 职责: 旧清单 entries + 新条目 → 按 path 去重合并；已有条目保留 created，刷新 updated/name。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:133`

### `index_purge`（function）— 源码第 154 行
- 职责: 剔除归属前缀或归属字段下的条目；删项目/工单目录后清清单用。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:154`

### `group`（function）— 源码第 175 行
- 职责: 清单条目 → 公共/项目/工单三级归属树；纯分组，不读正文。
- 位置: `ai_new/modules/agent/artifacts/private/_pure.py:175`
