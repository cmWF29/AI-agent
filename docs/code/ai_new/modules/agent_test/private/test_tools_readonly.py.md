---
source: ai_new/modules/agent_test/private/test_tools_readonly.py
hash: fd75dcf8a107a14fade7528093ffdc97689319155cbe2f5743434e1aae1a03cd
symbols:
- test_unknown_command_is_rejected
- test_sed_only_allows_quiet_print
- test_sed_print_forms_are_allowed
- test_find_query_predicates_pass_and_actions_do_not
- test_git_only_read_subcommands
- test_git_write_or_exec_switches_are_denied
- test_git_branch_is_readonly_and_takes_no_positional
- test_grep_needs_pattern_and_scope
- test_grep_shape_variants
- test_double_dash_ends_flags
- test_value_switch_forms
- test_positional_switch
- test_no_positional_mode
- test_rg_options_are_stripped
- test_only_string_lists_are_accepted
generated: gen_docs.py v1
updated_at: '2026-12-06T19:08:44'
---

# test_tools_readonly.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

只读检索白名单：形状表的每条分支都有用例，防止“漏一个旗标就是可写可执行”。

## 符号

### `test_unknown_command_is_rejected`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:21`

### `test_sed_only_allows_quiet_print`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:25`

### `test_sed_print_forms_are_allowed`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:39`

### `test_find_query_predicates_pass_and_actions_do_not`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:45`

### `test_git_only_read_subcommands`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:56`

### `test_git_write_or_exec_switches_are_denied`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:64`

### `test_git_branch_is_readonly_and_takes_no_positional`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:73`

### `test_grep_needs_pattern_and_scope`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:89`

### `test_grep_shape_variants`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:93`

### `test_double_dash_ends_flags`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:111`

### `test_value_switch_forms`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:115`

### `test_positional_switch`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:122`

### `test_no_positional_mode`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:125`

### `test_rg_options_are_stripped`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:134`

### `test_only_string_lists_are_accepted`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tools_readonly.py:148`
