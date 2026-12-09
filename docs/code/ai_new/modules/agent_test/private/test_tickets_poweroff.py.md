---
source: ai_new/modules/agent_test/private/test_tickets_poweroff.py
hash: 78559276b47678313417b5210e624bd2fc3ec502592873585ac7d6bc16172e43
symbols:
- yaml_encode
- yaml_decode
- __init__
- __init__
- _ticket
- setUp
- _path
- test_write_then_read_back_keeps_identity
- setUp
- test_record_without_identity_is_refused
- test_path_outside_module_is_refused
- setUp
- test_concurrent_append_keeps_both_sides
- setUp
- _seed
- test_crash_mid_write_keeps_previous_record
- test_recover_sweep_removes_orphan_and_keeps_record
- test_thread_falls_back_to_transcript
- test_long_thread_is_truncated_but_head_kept
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:25'
---

# test_tickets_poweroff.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工单档案的四种真实处境：正常、异常、并发、下电（恢复走 store 的回收）。

## 符号

### `yaml_encode`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:30`

### `yaml_decode`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:34`

### `__init__`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:42`

### `__init__`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:51`

### `_ticket`（function）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:58`

### `setUp`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:64`

### `_path`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:70`

### `test_write_then_read_back_keeps_identity`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:73`

### `setUp`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:83`

### `test_record_without_identity_is_refused`（method）— 源码第 88 行
- 职责: 没有 id 的档案落盘后，下游会把 null 卡片当工单——宁可不写。
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:88`

### `test_path_outside_module_is_refused`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:95`

### `setUp`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:104`

### `test_concurrent_append_keeps_both_sides`（method）— 源码第 112 行
- 职责: 两路同时追加备注：锁内读旧档再合并，盘上必须两边都在。
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:112`

### `setUp`（method）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:135`

### `_seed`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:141`

### `test_crash_mid_write_keeps_previous_record`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:152`

### `test_recover_sweep_removes_orphan_and_keeps_record`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:158`

### `test_thread_falls_back_to_transcript`（method）— 源码第 168 行
- 职责: 会话被回收后，往来对话从工单留档回填：重启/清理之后历程仍可回看。
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:168`

### `test_long_thread_is_truncated_but_head_kept`（method）— 源码第 177 行
- 职责: 长会话不许一次全量序列化：保留首条目标 + 最近上下文，并给出省略数。
- 位置: `ai_new/modules/agent_test/private/test_tickets_poweroff.py:177`
