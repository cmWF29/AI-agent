---
source: scripts/resilience_drill.py
hash: 328880c0d13e0ef0c19057e17bd86a6b668c7179574e85715cc7b6fc50a20da9
symbols:
- now
- _claim
- _settle
- _sweep
- _record
- _wait_file
- _check
- _spawn_child
- _child
- _kill
- scenario_kill_and_takeover
- scenario_concurrent_claim
- scenario_lease_sweep_abandon
- scenario_no_double_after_recover
- run_drill
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T04:59:31'
---

# resilience_drill.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

L4 韧性演练：真实子进程、真实文件锁台账、真实 kill -9。

## 符号

### `now`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:35`

### `_claim`（function）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:47`

### `_settle`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:53`

### `_sweep`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:59`

### `_record`（function）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:64`

### `_wait_file`（function）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:71`

### `_check`（function）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:80`

### `_spawn_child`（function）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:84`

### `_child`（function）— 源码第 98 行
- 职责: 子进程模式：占位、写结果文件、可选持有；父进程负责 kill。
- 位置: `scripts/resilience_drill.py:98`

### `_kill`（function）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:109`

### `scenario_kill_and_takeover`（function）— 源码第 121 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:121`

### `scenario_concurrent_claim`（function）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:150`

### `scenario_lease_sweep_abandon`（function）— 源码第 176 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:176`

### `scenario_no_double_after_recover`（function）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:193`

### `run_drill`（function）— 源码第 226 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:226`

### `main`（function）— 源码第 241 行
- 职责: （无 docstring）
- 位置: `scripts/resilience_drill.py:241`
