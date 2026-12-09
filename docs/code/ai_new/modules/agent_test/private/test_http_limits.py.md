---
source: ai_new/modules/agent_test/private/test_http_limits.py
hash: 67ba34cf01cb33a4ba74ed2415efb3c17385920dcd70d614aca0d6c5b3044052
symbols:
- log_message
- do_GET
- _serve
- test_over_limit_gets_503
- test_slow_connection_is_cut_by_timeout
- test_client_caller_is_overwritten
- test_batch_and_inputs_are_covered
generated: gen_docs.py v1
updated_at: '2026-12-09T17:52:27'
---

# test_http_limits.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

入站资源上限：慢速连接占不住线程，超并发直接 503（R-01）。

## 符号

### `log_message`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:23`

### `do_GET`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:26`

### `_serve`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:36`

### `test_over_limit_gets_503`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:46`

### `test_slow_connection_is_cut_by_timeout`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:58`

### `test_client_caller_is_overwritten`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:76`

### `test_batch_and_inputs_are_covered`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_limits.py:82`
