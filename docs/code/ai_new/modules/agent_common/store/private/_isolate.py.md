---
source: ai_new/modules/agent_common/store/private/_isolate.py
hash: 7c1ff43ebce02bfcfdcf35e077b6022ec0c27c7acf4a9ee4403b6afbdfca835a
symbols:
- _real
- _is_within
- _seg
- _bwrap_ready
- _cap_posix
- _cap_nt
- capabilities
- _legacy_dirs
- _configured_dirs
- _cwd_info
- _sandbox_info
- resolve_workspace
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _isolate.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

工作区路径解析与越界校验（只读能力，不写盘）。

## 符号

### `_real`（function）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:36`

### `_is_within`（function）— 源码第 40 行
- 职责: target_real 是否落在 root_real 之内（含相等）。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:40`

### `_seg`（function）— 源码第 49 行
- 职责: 路径段归一：拒绝 ``..`` 等越界片段；非法段返回空串。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:49`

### `_bwrap_ready`（function）— 源码第 59 行
- 职责: 强档是否真的能起：不只查 bwrap 在不在，还跑一次最小 namespace 探针。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:59`

### `_cap_posix`（function）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:91`

### `_cap_nt`（function）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:117`

### `capabilities`（function）— 源码第 142 行
- 职责: 当前 OS 的隔离档位报告；跨平台分支只在这里。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:142`

### `_legacy_dirs`（function）— 源码第 147 行
- 职责: 未配置自定义根：各层仍落在归属模块自己的 data 目录（存量行为，不迁移）。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:147`

### `_configured_dirs`（function）— 源码第 159 行
- 职责: 配置了自定义根：项目工作区整体收在根之下，固定分层子目录。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:159`

### `_cwd_info`（function）— 源码第 170 行
- 职责: 解析显式 cwd 并给出边界事实；策略由调用方（tools）决定，这里只算不判。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:170`

### `_sandbox_info`（function）— 源码第 207 行
- 职责: 给执行层的强档描述：Linux=bwrap mount，Windows=Job Object。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:207`

### `resolve_workspace`（function）— 源码第 242 行
- 职责: 解析项目工作区目录（含 ticket 子目录）并做越界校验。
- 位置: `ai_new/modules/agent_common/store/private/_isolate.py:242`
