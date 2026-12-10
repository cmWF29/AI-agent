---
source: scripts/run_cleanup.py
hash: c461a4c4dc4274b37d553a90d215f6d87ac138083cc9aeae9fa1116cbdefba44
symbols:
- _own
- stale_pids
- kill
- cleanup
generated: gen_docs.py v1
updated_at: '2026-12-10T11:55:32'
---

# run_cleanup.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

跑测前的清场：把上一轮残留的分片/服务进程杀掉，写成脚本，不再在命令行里临时 kill。

## 符号

### `_own`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `scripts/run_cleanup.py:16`

### `stale_pids`（function）— 源码第 20 行
- 职责: 返回还活着的、命令行命中标记的 pid（排除自己和父进程）。
- 位置: `scripts/run_cleanup.py:20`

### `kill`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `scripts/run_cleanup.py:59`

### `cleanup`（function）— 源码第 69 行
- 职责: 清掉残留，返回被杀掉的 pid 列表。
- 位置: `scripts/run_cleanup.py:69`
