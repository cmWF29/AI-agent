# llm（agent_common/llm）

## 职责边界

模型调用的编码/解码与传输：把对话编码成线上载荷、发请求、解 SSE、还原成对话结果。
不负责回合控制（react）、不负责提示词与角色（library/seed）、不负责用量账本口径（ops）。

## 设计意图

把"编码/解码/传输"与"回合策略"分开，是为了换供应商时只改这一层：`encode`/`decode_sse` 是纯函数，
可以用固定载荷做回归；`chat`/`chat_stream` 才碰网络。历史教训是供应商差异（SSE 字段、错误体）
一旦泄进 react，就会出现"某家模型失败被当成工具失败重试"的怪象。

## 不变量

1. **流式与同步共用同一份解码**：SSE 事件 → 对话结果的转换只有一处实现，避免两条路径语义漂移。
2. 重试与超时口径在这里定一次；上层不许再叠加"再试三次"。
3. 密钥只从 config 取（`llm.api_key`），不读环境变量直连；日志与回执不得带密钥。
4. 解码失败要保留原始事件片段（截断到上限）用于排障，不能只回"解析失败"。
5. 用量（prompt/completion tokens）以供应商回包为准；缺字段时显式记 unknown，不猜。

## 状态机与时序

配置 → encode（纯函数）→ 传输（net，带超时）→ decode（SSE 增量或整包）→ 返回对话结果 +
usage。取消由上层取消位传递，这一层只负责关闭连接。

## 失败与恢复

- HTTP 非 2xx：错误体按供应商格式解出 code/message，回包保留状态码。
- SSE 半途断开：返回已累积的内容并标 `truncated`，由 react 决定是否重跑。
- 超时：与 exec 同口径（显式秒数），不无限等。

## 边界：不该做什么

- 不要在 llm 里拼提示词或做角色判断（那是 seed/library 的活）。
- 不要在 llm 里落盘用量（写盘必须经 runtime.apply，用量口径归 ops）。
- 不要给不同供应商在 react 里开特例分支。

## 改动路径

1. `agent_common/llm/__init__.py`：四个路由（`encode/decode_sse/chat/chat_stream`）。
2. `agent_common/llm/private/`：纯函数编码与 SSE 解析。
3. 改完跑 `python3 scripts/run_tests.py --modules test_llm`；换供应商先补解码样本用例。
