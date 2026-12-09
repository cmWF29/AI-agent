---
source: ai_new/modules/agent/projects/__init__.py
hash: 969b74466b6d98800a6f07845477ec7cae1b24298bf2453ba3c04f504a72a3ce
symbols:
- _msg_tpl
- _cfg_paths
- _cfg_logs
- _record
- _project_root
- setup
- _route_create
- _route_set_root
- _route_workspace
- _route_toggle
- _ticket_glob
- _purge_tickets
- _purge_sessions
- _purge_legacy_ticket_logs
- _purge_ticket_knowledge
- _purge_project_tree
- _purge_indexes
- _route_remove
- _route_rename
- _as_handler
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-projects.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目模块：项目档案。只有纯函数，取数/落盘由需求完成。

## 符号

### `_msg_tpl`（function）— 源码第 7 行
- 职责: 消息模板表：项目模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/projects/__init__.py:7`

### `_cfg_paths`（function）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/__init__.py:14`

### `_cfg_logs`（function）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/__init__.py:19`

### `_record`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/__init__.py:24`

### `_project_root`（function）— 源码第 29 行
- 职责: 项目根路径的唯一校验入口：非空时必须经 store 的 absolute/realpath/越界守卫。
- 位置: `ai_new/modules/agent/projects/__init__.py:29`

### `setup`（function）— 源码第 46 行
- 职责: 装配入口：注册纯函数；组合逻辑在 demand_engine/data/demands/projects-*.json。
- 位置: `ai_new/modules/agent/projects/__init__.py:46`

### `_route_create`（function）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/__init__.py:74`

### `_route_set_root`（function）— 源码第 98 行
- 职责: 设置项目路径：读档→守卫→路径校验→写档案；不迁移既有数据，只改变后续工作区解析。
- 位置: `ai_new/modules/agent/projects/__init__.py:98`

### `_route_workspace`（function）— 源码第 121 行
- 职责: 项目工作区只读视图：根路径、公共层、工单隔离目录与当前隔离档位。
- 位置: `ai_new/modules/agent/projects/__init__.py:121`

### `_route_toggle`（function）— 源码第 160 行
- 职责: 项目启停闭环：读档 → 纯函数翻转覆盖层禁用清单 → 写回项目档案；定义正文不回写公共库。
- 位置: `ai_new/modules/agent/projects/__init__.py:160`

### `_ticket_glob`（function）— 源码第 215 行
- 职责: 清扫用宽 glob：工单目录大小写由历史数据决定，不能只认 `T-`。
- 位置: `ai_new/modules/agent/projects/__init__.py:215`

### `_purge_tickets`（function）— 源码第 228 行
- 职责: 真删项目时清掉它名下的工单：工单必属项目，不能留指向空项目的孤儿单。
- 位置: `ai_new/modules/agent/projects/__init__.py:228`

### `_purge_sessions`（function）— 源码第 256 行
- 职责: 清掉挂在被删项目/工单上的 PM/角色会话。
- 位置: `ai_new/modules/agent/projects/__init__.py:256`

### `_purge_legacy_ticket_logs`（function）— 源码第 291 行
- 职责: 清旧布局的工单日志目录：`tickets/<tid>/`。
- 位置: `ai_new/modules/agent/projects/__init__.py:291`

### `_purge_ticket_knowledge`（function）— 源码第 312 行
- 职责: 清掉被删工单的 ticket 层知识；该层前缀 tickets/<tid>，tid 经 store.id 归一为小写。
- 位置: `ai_new/modules/agent/projects/__init__.py:312`

### `_purge_project_tree`（function）— 源码第 327 行
- 职责: 清掉项目在某个模块里的整棵前缀目录。
- 位置: `ai_new/modules/agent/projects/__init__.py:327`

### `_purge_indexes`（function）— 源码第 339 行
- 职责: 索引也是项目归属的一部分：目录删完必须同时摘掉知识/产物/日志清单条目。
- 位置: `ai_new/modules/agent/projects/__init__.py:339`

### `_route_remove`（function）— 源码第 355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/__init__.py:355`

### `_route_rename`（function）— 源码第 409 行
- 职责: 改名只改显示名，项目 id 是稳定身份，不跟着名字漂移。
- 位置: `ai_new/modules/agent/projects/__init__.py:409`

### `_as_handler`（function）— 源码第 447 行
- 职责: 装配适配：纯函数只收 payload，路由协议仍是 fn(ctx, payload)；paths 缺省注入。
- 位置: `ai_new/modules/agent/projects/__init__.py:447`
