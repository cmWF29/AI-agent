---
source: ai_new/modules/agent_common/host/private/_probe.py
hash: 66368a0991968cee1e9767f02b0f8416d33432f05730d3c48be38bc9349eb4b9
symbols:
- _norm_pkg
- _import_name
- _win_mem
- _mem
- _disk
- _load
- info
- env
- which
- importable
- executable
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _probe.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-host.md 尚未写，按 docs/design/README.md 模板补）

## 概览

机器读数实现（Linux /proc，Windows 走 GlobalMemoryStatusEx；拿不到显式为空）。

## 符号

### `_norm_pkg`（function）— 源码第 27 行
- 职责: pip 名归一化：小写，连字符/下划线/点统一成连字符，便于对照表查找。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:27`

### `_import_name`（function）— 源码第 35 行
- 职责: pip 规范名 → 探测用的导入名；对照表优先，未收录则连字符转下划线兜底。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:35`

### `_win_mem`（function）— 源码第 44 行
- 职责: Windows 物理内存读数：GlobalMemoryStatusEx；拿不到返回 None。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:44`

### `_mem`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:72`

### `_disk`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:97`

### `_load`（function）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:105`

### `info`（function）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:112`

### `env`（function）— 源码第 116 行
- 职责: 读一个环境变量：部署差异是主机事实，不是某个模块的知识。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:116`

### `which`（function）— 源码第 121 行
- 职责: 探测一个 CLI 命令是否在 PATH：命令可用性是主机事实，归 host。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:121`

### `importable`（function）— 源码第 128 行
- 职责: 探测一个 Python 包当前解释器能否导入；pip 名先对照成导入名再 find_spec。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:128`

### `executable`（function）— 源码第 141 行
- 职责: 当前解释器路径：装包要用同一个 Python，避免装进别的环境。
- 位置: `ai_new/modules/agent_common/host/private/_probe.py:141`
