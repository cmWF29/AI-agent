---
source: ai_new/modules/agent_test/private/_scenes_kit.py
hash: 9b99f43940085d1188e721fe245e64087c090bb2b41f35376be3b0bb6cb08675
symbols:
- load_cases
- free_port
- make_root
- boot
- stop
- spawn
- http_status
- tokens
- scan
- valid_files
- orphan_tmp
- run_threads
- snapshot
- changed
- _lookup
- _resolve
- run_chain
generated: gen_docs.py v1
updated_at: '2026-12-10T11:55:28'
---

# _scenes_kit.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

逐需求场景用例的公共工具：真装配、真进程、令牌取证、盘上完整性检查。

## 符号

### `load_cases`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:29`

### `free_port`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:34`

### `make_root`（function）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:42`

### `boot`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:54`

### `stop`（function）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:61`

### `spawn`（function）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:78`

### `http_status`（function）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:107`

### `tokens`（function）— 源码第 117 行
- 职责: 这条需求的取证令牌：从它自己的 payload 里挑一个字符串字段注入。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:117`

### `scan`（function）— 源码第 128 行
- 职责: 数令牌在数据根里出现几次，并返回命中文件。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:128`

### `valid_files`（function）— 源码第 149 行
- 职责: 需求动过的文件必须是完整的一版：.json 要能解析且非空；锁文件本来就空，跳过。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:149`

### `orphan_tmp`（function）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:173`

### `run_threads`（function）— 源码第 177 行
- 职责: 起 n 个真线程同时跑 fn(i)，返回结果与异常。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:177`

### `snapshot`（function）— 源码第 202 行
- 职责: 数据根快照：只记普通文件的 size/mtime/行数，用来判断"这条需求到底动了哪些盘"。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:202`

### `changed`（function）— 源码第 219 行
- 职责: 新增或内容变大/改过的文件（按路径）。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:219`

### `_lookup`（function）— 源码第 229 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:229`

### `_resolve`（function）— 源码第 239 行
- 职责: 把需求 with 里的 get/lit 树按当前环境求值。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:239`

### `run_chain`（function）— 源码第 252 行
- 职责: 按需求自己声明的 do 链逐步执行（不是只跑第一步）。
- 位置: `ai_new/modules/agent_test/private/_scenes_kit.py:252`
