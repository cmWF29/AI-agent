---
source: ai_new/modules/agent_test/private/test_projects_scenarios.py
hash: bcf115d941ac98ad12fe8fd846a8dffba4ee17a1d159e907fc3acd9235b3e84f
symbols:
- _rec
- test_build_keeps_only_override_layer
- test_record_path_follows_template
- test_screen_drops_non_records
- test_archive_blocked_by_open_tickets
- test_archive_twice_rejected
- test_archived_project_is_readonly
- test_missing_and_conflict_are_structured
- test_rename_keeps_single_version
- test_crash_mid_write_keeps_previous_full_record
- test_restart_rebuilds_from_disk_record
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:24'
---

# test_projects_scenarios.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目档案的五种处境：正常、异常、高并发、下电、恢复。

## 符号

### `_rec`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:29`

### `test_build_keeps_only_override_layer`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:37`

### `test_record_path_follows_template`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:46`

### `test_screen_drops_non_records`（method）— 源码第 50 行
- 职责: messages.yaml 这类文案文件没有 id，不能渲染成空壳卡片。
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:50`

### `test_archive_blocked_by_open_tickets`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:58`

### `test_archive_twice_rejected`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:65`

### `test_archived_project_is_readonly`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:69`

### `test_missing_and_conflict_are_structured`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:75`

### `test_rename_keeps_single_version`（method）— 源码第 81 行
- 职责: 同一档案被反复改名：每次都在盘上整档替换，最后的盘面必须是某一版完整档案。
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:81`

### `test_crash_mid_write_keeps_previous_full_record`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:107`

### `test_restart_rebuilds_from_disk_record`（method）— 源码第 126 行
- 职责: 重启后按盘上档案重新成形：归档位、root、覆盖层都不该丢。
- 位置: `ai_new/modules/agent_test/private/test_projects_scenarios.py:126`
