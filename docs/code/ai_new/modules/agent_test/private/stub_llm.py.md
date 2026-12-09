---
source: ai_new/modules/agent_test/private/stub_llm.py
hash: 181e4faba91e687ee96e5e722ef039de58f232bd4cc3095edf6f6292e0de7e45
symbols:
- __init__
- bump
- __init__
- _tool_frame
- _text_frames
- _structured_frames
- _session_key
- _filler
- _checks_paths
- _write_path
- _sse_payload
- log_message
- _read_body
- do_POST
- _frames
- start_stub
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# stub_llm.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本地打桩 LLM 服务：把被测系统的模型 endpoint 指到本地桩，脚本化/随机回响应并注入故障。

## 符号

### `__init__`（method）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:24`

### `bump`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:33`

### `__init__`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:50`

### `_tool_frame`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:68`

### `_text_frames`（function）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:76`

### `_structured_frames`（function）— 源码第 85 行
- 职责: 收口步结构化输出：reply 进气泡，stage/summary 随 JSON 一并交被测侧解析。
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:85`

### `_session_key`（function）— 源码第 90 行
- 职责: 工单 id 作会话键：工单号在首条 user 指令里（system 只有公共规则与流程段）。
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:90`

### `_filler`（function）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:141`

### `_checks_paths`（function）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:158`

### `_write_path`（function）— 源码第 165 行
- 职责: 把验收 glob 模式落成一个可命中该模式的具体路径；桩模拟用，规则以后端契约为准。
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:165`

### `_sse_payload`（function）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:184`

### `log_message`（method）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:193`

### `_read_body`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:196`

### `do_POST`（method）— 源码第 204 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:204`

### `_frames`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:280`

### `start_stub`（function）— 源码第 515 行
- 职责: 起桩服务（守护线程），返回 (server, thread, base_url)。
- 位置: `ai_new/modules/agent_test/private/stub_llm.py:515`
