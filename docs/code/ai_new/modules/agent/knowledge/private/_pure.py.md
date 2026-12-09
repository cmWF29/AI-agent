---
source: ai_new/modules/agent/knowledge/private/_pure.py
hash: eb4dd11db7318c0c07a66e0d91e5490bbc1a741257c53121a58fc2bd3582f767
symbols:
- _glob_one
- _glob
- _glob_path
- _bad
- scope
- doc
- view
- present
- screen
- overview
- index
- search
- compose
- missing
- removed
- project_dir
- project_prefix
- entry
- index_upsert
- index_purge
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-knowledge.md 尚未写，按 docs/design/README.md 模板补）

## 概览

知识模块的纯函数：输入数据，输出形状。不读盘、不取时间、不调服务。

## 符号

### `_glob_one`（function）— 源码第 4 行
- 职责: `*` `?` 通配，纯字符比较，不借标准库。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:4`

### `_glob`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:21`

### `_glob_path`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:27`

### `_bad`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:41`

### `scope`（function）— 源码第 45 行
- 职责: layer + 已归一化的 project/ticket id → 相对前缀。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:45`

### `doc`（function）— 源码第 70 行
- 职责: 前缀 + 已归一化的文档名 → 文档相对路径。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:70`

### `view`（function）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:83`

### `present`（function）— 源码第 89 行
- 职责: 取文后定型：空文本返 not_found，否则返视图。分支在模块内部。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:89`

### `screen`（function）— 源码第 97 行
- 职责: 列表：rows 是相对路径列表，这里只挑文件名与长度。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:97`

### `overview`（function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:108`

### `index`（function）— 源码第 121 行
- 职责: 整树路径 + 工单记录 → 扁平 items 与「公共/项目/工单/文档」归属树。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:121`

### `search`（function）— 源码第 208 行
- 职责: rows: [{path,text}]；按内容与路径匹配，截 400 字。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:208`

### `compose`（function）— 源码第 224 行
- 职责: rows: [{path,text}]；按前缀顺序拼注入块，按字符上限截断。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:224`

### `missing`（function）— 源码第 248 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:248`

### `removed`（function）— 源码第 255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:255`

### `project_dir`（function）— 源码第 259 行
- 职责: 项目知识目录相对路径。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:259`

### `project_prefix`（function）— 源码第 267 行
- 职责: 项目层知识注入前缀（与 compose 前缀约定一致）。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:267`

### `entry`（function）— 源码第 274 行
- 职责: 清单条目成形：知识恒 category=knowledge、doc_kind=None、source=llm。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:274`

### `index_upsert`（function）— 源码第 293 行
- 职责: 旧清单 entries + 新条目 → 按 path 去重合并；已有条目保留 created，刷新 updated/name。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:293`

### `index_purge`（function）— 源码第 314 行
- 职责: 剔除归属前缀或归属字段下的条目；删项目/工单目录后清清单用。
- 位置: `ai_new/modules/agent/knowledge/private/_pure.py:314`
