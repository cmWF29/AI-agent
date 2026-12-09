---
source: ai_new/modules/agent_test/private/test_store_poweroff.py
hash: a8eb0c066c139391dfe46ffcf7117ecde2f8270e2904deb23a19892eb0b09f92
symbols:
- __init__
- setUp
- _crash_mid_write
- _age
- test_poweroff_keeps_previous_version_and_ignores_tmp
- test_recover_sweep_removes_orphan_tmp_only
- test_recover_sweep_keeps_fresh_tmp
- test_recover_sweep_is_idempotent
- test_poweroff_sweep_spans_multiple_modules
- test_recover_sweep_survives_partial_failure
- test_orphan_scan_uses_external_clock
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:24'
---

# test_store_poweroff.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

下电与恢复：进程被强杀那一刻，盘上是什么样。

## 符号

### `__init__`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:23`

### `setUp`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:34`

### `_crash_mid_write`（method）— 源码第 42 行
- 职责: 模拟"临时文件已建、改名未发生"：正文还是旧版，旁边躺着一支没收起的笔。
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:42`

### `_age`（method）— 源码第 51 行
- 职责: 把 mtime 推回过去：模拟"这支笔已经放了很久"，否则阈值会正确地保护它。
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:51`

### `test_poweroff_keeps_previous_version_and_ignores_tmp`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:57`

### `test_recover_sweep_removes_orphan_tmp_only`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:63`

### `test_recover_sweep_keeps_fresh_tmp`（method）— 源码第 74 行
- 职责: 正在写的临时文件也是"新"的：阈值内不删，否则会删掉别人手里那支笔。
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:74`

### `test_recover_sweep_is_idempotent`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:83`

### `test_poweroff_sweep_spans_multiple_modules`（method）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:91`

### `test_recover_sweep_survives_partial_failure`（method）— 源码第 103 行
- 职责: 删一半失败（权限/占用）不能整体失败：下电回收是尽力而为，失败项要留证据。
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:103`

### `test_orphan_scan_uses_external_clock`（method）— 源码第 114 行
- 职责: 扫描不读自己的时钟：now 由调用方给，回放与测试才能复现。
- 位置: `ai_new/modules/agent_test/private/test_store_poweroff.py:114`
