---
source: ai_new/modules/agent_test/private/load_test.py
hash: dd089d7f6a8fb479a0df68c201744a368e2ac57c62b946a91e4a94cc7f2372b7
symbols:
- start_stub
- clean_business
- assemble
- run_demand
- make_project
- make_ticket
- _ids_from_glob
- _current_rss_mb
- mem_snapshot
- _alive_futures
- join_background
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# load_test.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

并发压测：N 个项目 × M 个工单并发跑，LLM 全程走本地打桩网络服务，不接真实上游。

## 符号

### `start_stub`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/load_test.py:35`

### `clean_business`（function）— 源码第 47 行
- 职责: 清空业务档案：项目/工单/会话/知识/产物；保留 library 种子与配置。返回删除条目数。
- 位置: `ai_new/modules/agent_test/private/load_test.py:47`

### `assemble`（function）— 源码第 75 行
- 职责: 装配 ctx：llm 指桩，审计单检查关闭。
- 位置: `ai_new/modules/agent_test/private/load_test.py:75`

### `run_demand`（function）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/load_test.py:119`

### `make_project`（function）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/load_test.py:123`

### `make_ticket`（function）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/load_test.py:131`

### `_ids_from_glob`（function）— 源码第 150 行
- 职责: 从 glob 相对路径解析记录 id：工单 tickets/T-x/ticket.yaml → T-x；会话 sessions/pm-1.yaml → pm-1。
- 位置: `ai_new/modules/agent_test/private/load_test.py:150`

### `_current_rss_mb`（function）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/load_test.py:166`

### `mem_snapshot`（function）— 源码第 176 行
- 职责: 采样内存与运行期回收面：当前/峰值 RSS、存活线程、死线程字典、草稿槽、订阅者。
- 位置: `ai_new/modules/agent_test/private/load_test.py:176`

### `_alive_futures`（function）— 源码第 189 行
- 职责: 当前尚未收尾的后台会话任务 Future（异步运行时双池口径）。
- 位置: `ai_new/modules/agent_test/private/load_test.py:189`

### `join_background`（function）— 源码第 194 行
- 职责: 等后台会话任务收敛；回催会再 dispatch 同 key，轮询到无在途 Future。
- 位置: `ai_new/modules/agent_test/private/load_test.py:194`

### `main`（function）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/load_test.py:217`
