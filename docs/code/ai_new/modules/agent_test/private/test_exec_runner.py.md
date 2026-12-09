---
source: ai_new/modules/agent_test/private/test_exec_runner.py
hash: 5774083705be207659dacf17fcf87cba9f4a1bd027cde5643d118d2fe0e314d5
symbols:
- __init__
- read
- __init__
- write
- drain
- close
- __init__
- wait
- kill
- __init__
- stream_put
- cancelled
- __init__
- call
- __init__
- test_virtual_path
- test_bwrap_command
- test_arun_validation
- test_arun_real_and_stdin
- test_child_that_never_reads_stdin_still_times_out
- test_arun_timeout_and_cancel
- test_arun_spawn_and_winjob
- test_arun_error_cap_and_stream
- test_arun_output_cap_truncates_and_reports
- test_arun_output_cap_zero_means_unlimited
- test_arun_output_cap_defaults_to_module_constant
- test_arun_stderr_is_capped_too
- test_arun_stream_draft_skips_dropped_lines
- test_arun_long_line_does_not_stall
- __init__
- read
- test_lines_are_split_on_newline
- test_empty_line_and_crlf
- test_overlong_line_is_delivered_in_chunks_without_loss
- test_partial_line_split_across_reads
- test_multibyte_char_split_at_chunk_boundary
- test_crlf_split_at_chunk_boundary
- test_invalid_bytes_are_replaced_not_raised
- test_holdback_table
- _collect
generated: gen_docs.py v1
updated_at: '2026-11-26T00:06:37'
---

# test_exec_runner.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

进程执行：虚拟路径、bwrap 组装、argv/命令探测、超时/打断、Job Object 与错误收口。

## 符号

### `__init__`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:19`

### `read`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:22`

### `__init__`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:27`

### `write`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:32`

### `drain`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:37`

### `close`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:41`

### `__init__`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:46`

### `wait`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:55`

### `kill`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:60`

### `__init__`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:66`

### `stream_put`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:70`

### `cancelled`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:73`

### `__init__`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:78`

### `call`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:81`

### `__init__`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:86`

### `test_virtual_path`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:92`

### `test_bwrap_command`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:100`

### `test_arun_validation`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:137`

### `test_arun_real_and_stdin`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:145`

### `test_child_that_never_reads_stdin_still_times_out`（method）— 源码第 156 行
- 职责: 子进程不读 stdin 时，喂数据不能把超时看护挡住（R-10）。
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:156`

### `test_arun_timeout_and_cancel`（method）— 源码第 169 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:169`

### `test_arun_spawn_and_winjob`（method）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:185`

### `test_arun_error_cap_and_stream`（method）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:206`

### `test_arun_output_cap_truncates_and_reports`（method）— 源码第 218 行
- 职责: 输出超限：只留上限内的部分，如实回带 truncated 与丢弃量；进程本身照常跑完。
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:218`

### `test_arun_output_cap_zero_means_unlimited`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:231`

### `test_arun_output_cap_defaults_to_module_constant`（method）— 源码第 240 行
- 职责: 调用方不传上限时取模块常量，不在函数体里藏第二个默认值。
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:240`

### `test_arun_stderr_is_capped_too`（method）— 源码第 250 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:250`

### `test_arun_stream_draft_skips_dropped_lines`（method）— 源码第 258 行
- 职责: 被丢弃的行不再进运行期草稿：旁路缓冲同样有界。
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:258`

### `test_arun_long_line_does_not_stall`（method）— 源码第 268 行
- 职责: 单行远超管道缓冲上限：回退按块读完，进程不会因没人读管道而卡到超时。
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:268`

### `__init__`（method）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:285`

### `read`（method）— 源码第 289 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:289`

### `test_lines_are_split_on_newline`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:302`

### `test_empty_line_and_crlf`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:306`

### `test_overlong_line_is_delivered_in_chunks_without_loss`（method）— 源码第 310 行
- 职责: 单行远超 asyncio readline 上限：不再抛错丢数据，按块原样交出。
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:310`

### `test_partial_line_split_across_reads`（method）— 源码第 317 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:317`

### `test_multibyte_char_split_at_chunk_boundary`（method）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:321`

### `test_crlf_split_at_chunk_boundary`（method）— 源码第 328 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:328`

### `test_invalid_bytes_are_replaced_not_raised`（method）— 源码第 332 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:332`

### `test_holdback_table`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:336`

### `_collect`（function）— 源码第 348 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_exec_runner.py:348`
