---
source: ai_new/modules/agent_test/private/_fixtures.py
hash: 48d891d5df58a508c62cb19a68cfd8080668c01d405240ea25f9317cb165c156
symbols:
- module_dir
- module_data
- _tracked_data
- _tracked_pairs
- _prune_untracked_runtime
- _neutralize_cloud
- stage
- write_config
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _fixtures.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

验收用的路径与暂存：验证者只读被验证对象，不改它的数据。

## 符号

### `module_dir`（function）— 源码第 18 行
- 职责: 模块目录：组下面一层就是模块；"组即模块"（如 agent_test）也成立。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:18`

### `module_data`（function）— 源码第 24 行
- 职责: 某个模块自己的数据目录（部署覆盖优先，布局镜像 modules/）。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:24`

### `_tracked_data`（function）— 源码第 34 行
- 职责: 仓库里被 git 跟踪的数据文件集合（相对 ai_new/modules）。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:34`

### `_tracked_pairs`（function）— 源码第 59 行
- 职责: (源相对 modules 的路径, 暂存内的相对路径) 对：一次 git 查询，供 stage 逐文件复制。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:59`

### `_prune_untracked_runtime`（function）— 源码第 80 行
- 职责: 拷完之后剔掉运行时产物：只保留 git 跟踪的数据文件。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:80`

### `_neutralize_cloud`（function）— 源码第 105 行
- 职责: 把测试根里的云端 profile 指向"必然拒绝"的本地端口。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:105`

### `stage`（function）— 源码第 131 行
- 职责: 把每个模块自己的数据拷到 dest（布局镜像 modules/），返回 dest。
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:131`

### `write_config`（function）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/_fixtures.py:163`
