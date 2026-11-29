---
source: scripts/purge_orphan_projects.py
hash: 39d0c43317cec50a1f1a6b617cc1908b296de63dc30fb1bb8221dec7b690cc0e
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

清理没有项目档案承载的孤儿项目数据：知识 / 交付件 / 日志 / 工单四处一并摘除。

## 符号

### `_agent_root`（function）
- 职责: 接受部署根（含 agent/）或 agent 数据根本身。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_module_root`（function）
- 职责: 模块数据根：兼容扁平 `agent/<module>/` 与部署版 `agent/<module>/data/`。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_load_yaml`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_records`（function）
- 职责: 项目档案：id(小写) -> 原始 id。api/messages 等非档案 yaml 不计入。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_index_entries`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_project_dirs`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_ticket_dirs`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_session_files`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_live_ticket_ids`（function）
- 职责: 活工单：档案仍在 `tickets/projects/<pid>/tickets/<tid>/ticket.yaml` 上。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_legacy_ticket_dirs`（function）
- 职责: 旧布局的工单级目录：`<module>/tickets/<tid>/`，新布局已收进 projects 树。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `plan`（function）
- 职责: 盘点孤儿项目：不写盘。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_backup_file`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `apply`（function）
- 职责: 备份后清理；返回执行报告与 manifest 路径。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_print_plan`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
