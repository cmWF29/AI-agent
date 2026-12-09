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
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

孤儿项目清理脚本：只认无档案承载的项目，目录/索引/工单一并摘除，且幂等。

## 符号

### `_write`（function）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_orphan_projects.py:15`

### `_tree`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_orphan_projects.py:21`

### `test_plan_apply_and_idempotent`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_orphan_projects.py:40`

### `test_nested_module_data_layout`（method）— 源码第 63 行
- 职责: 部署版把运行数据放在 <module>/data/ 下，盘点必须认这套布局。
- 位置: `ai_new/modules/agent_test/private/test_orphan_projects.py:63`

### `test_legacy_ticket_dirs_are_purged_even_without_project_orphans`（method）— 源码第 88 行
- 职责: 旧布局 `<module>/tickets/<tid>/` 也按工单档案判活；tool/ 是审计桶，不动。
- 位置: `ai_new/modules/agent_test/private/test_orphan_projects.py:88`

### `test_plan_accepts_agent_root_and_ignores_non_record_yaml`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_orphan_projects.py:109`
