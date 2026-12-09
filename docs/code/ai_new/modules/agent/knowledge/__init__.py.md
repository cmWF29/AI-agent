---
source: ai_new/modules/agent/knowledge/__init__.py
hash: d16fd7b6983cb07a7ccd99c605718ea6ff8aa2ff1d26c6ad035800f08b589faa
symbols:
- setup
- _cfg
- _route_save
- _route_purge
- _route_doc_meta
- _as_handler
- _msg_tpl
- _cfg_paths
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-knowledge.md 尚未写，按 docs/design/README.md 模板补）

## 概览

知识模块：三层知识（public/project/ticket）的形状计算。

## 符号

### `setup`（function）— 源码第 10 行
- 职责: 装配入口：注册纯函数。
- 位置: `ai_new/modules/agent/knowledge/__init__.py:10`

### `_cfg`（function）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/__init__.py:58`

### `_route_save`（function）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/__init__.py:63`

### `_route_purge`（function）— 源码第 146 行
- 职责: 删项目/工单时清知识索引：目录删掉还不够，清单条目也是业务事实的一部分。
- 位置: `ai_new/modules/agent/knowledge/__init__.py:146`

### `_route_doc_meta`（function）— 源码第 182 行
- 职责: 只读：读文档版本元数据；先做越界校验，路径落在知识模块数据根之内才读。
- 位置: `ai_new/modules/agent/knowledge/__init__.py:182`

### `_as_handler`（function）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/__init__.py:199`

### `_msg_tpl`（function）— 源码第 208 行
- 职责: 消息模板表：知识模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/knowledge/__init__.py:208`

### `_cfg_paths`（function）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/knowledge/__init__.py:215`
