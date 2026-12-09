---
source: scripts/purge_orphan_projects.py
hash: 831e1f0211e09f37e39bf32a3b217d07f6a566e8e24e9343cbda73fc5bf023fa
symbols:
- _agent_root
- _module_root
- _load_yaml
- _records
- _index_entries
- _project_dirs
- _ticket_dirs
- _session_files
- _live_ticket_ids
- _legacy_ticket_dirs
- plan
- _backup_file
- apply
- _print_plan
- main
generated: gen_docs.py v1
updated_at: '2026-11-29T18:12:32'
---

# purge_orphan_projects.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

清理没有项目档案承载的孤儿项目数据：知识 / 交付件 / 日志 / 工单四处一并摘除。

## 符号

### `_agent_root`（function）— 源码第 39 行
- 职责: 接受部署根（含 agent/）或 agent 数据根本身。
- 位置: `scripts/purge_orphan_projects.py:39`

### `_module_root`（function）— 源码第 47 行
- 职责: 模块数据根：兼容扁平 `agent/<module>/` 与部署版 `agent/<module>/data/`。
- 位置: `scripts/purge_orphan_projects.py:47`

### `_load_yaml`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:53`

### `_records`（function）— 源码第 61 行
- 职责: 项目档案：id(小写) -> 原始 id。api/messages 等非档案 yaml 不计入。
- 位置: `scripts/purge_orphan_projects.py:61`

### `_index_entries`（function）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:76`

### `_project_dirs`（function）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:83`

### `_ticket_dirs`（function）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:90`

### `_session_files`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:97`

### `_live_ticket_ids`（function）— 源码第 109 行
- 职责: 活工单：档案仍在 `tickets/projects/<pid>/tickets/<tid>/ticket.yaml` 上。
- 位置: `scripts/purge_orphan_projects.py:109`

### `_legacy_ticket_dirs`（function）— 源码第 123 行
- 职责: 旧布局的工单级目录：`<module>/tickets/<tid>/`，新布局已收进 projects 树。
- 位置: `scripts/purge_orphan_projects.py:123`

### `plan`（function）— 源码第 142 行
- 职责: 盘点孤儿项目：不写盘。
- 位置: `scripts/purge_orphan_projects.py:142`

### `_backup_file`（function）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:193`

### `apply`（function）— 源码第 199 行
- 职责: 备份后清理；返回执行报告与 manifest 路径。
- 位置: `scripts/purge_orphan_projects.py:199`

### `_print_plan`（function）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:280`

### `main`（function）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_projects.py:302`
