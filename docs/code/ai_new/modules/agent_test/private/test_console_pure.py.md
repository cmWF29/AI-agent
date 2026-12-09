---
source: ai_new/modules/agent_test/private/test_console_pure.py
hash: 18fa7130948d57cf349a1b9556039c7b8e2e88c6e2a362239d151ef2b0c7c278
symbols:
- _view
- _console
- test_time_and_burst_pure_functions
- test_shared_status_labels_do_not_diverge_across_views
- test_ticket_chat_is_im_but_keeps_every_control
- test_projects_are_conversation_lists_and_workspace_is_folded_last
- test_copy_is_short_and_im_shell_exists
generated: gen_docs.py v1
updated_at: '2026-12-01T01:34:32'
---

# test_console_pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

控制台纯函数与 IM 视图契约：先钉住时间、分组和既有控件，再允许动样式。

## 符号

### `_view`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:23`

### `_console`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:27`

### `test_time_and_burst_pure_functions`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:71`

### `test_shared_status_labels_do_not_diverge_across_views`（method）— 源码第 90 行
- 职责: 同一状态词在多页出现时必须同名：状态可以多处声明，但不能各叫各的。
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:90`

### `test_ticket_chat_is_im_but_keeps_every_control`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:103`

### `test_projects_are_conversation_lists_and_workspace_is_folded_last`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:127`

### `test_copy_is_short_and_im_shell_exists`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_console_pure.py:162`
