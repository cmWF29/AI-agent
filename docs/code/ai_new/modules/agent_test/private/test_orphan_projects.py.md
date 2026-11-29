---
source: ai_new/modules/agent_test/private/test_orphan_projects.py
hash: fef29a9d057b2fa9d75da6bba5cf6a003f9ac98acd5f163310c7304fb59049f3
symbols:
- _write
- _tree
- test_plan_apply_and_idempotent
- test_nested_module_data_layout
- test_legacy_ticket_dirs_are_purged_even_without_project_orphans
- test_plan_accepts_agent_root_and_ignores_non_record_yaml
generated: gen_docs.py v1
updated_at: '2026-11-29T18:12:31'
---

# test_orphan_projects.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

孤儿项目清理脚本：只认无档案承载的项目，目录/索引/工单一并摘除，且幂等。

## 符号

### `_write`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tree`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_plan_apply_and_idempotent`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_nested_module_data_layout`（method）
- 职责: 部署版把运行数据放在 <module>/data/ 下，盘点必须认这套布局。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_legacy_ticket_dirs_are_purged_even_without_project_orphans`（method）
- 职责: 旧布局 `<module>/tickets/<tid>/` 也按工单档案判活；tool/ 是审计桶，不动。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_plan_accepts_agent_root_and_ignores_non_record_yaml`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
