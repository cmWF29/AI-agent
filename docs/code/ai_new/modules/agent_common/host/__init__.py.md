---
source: ai_new/modules/agent_common/host/__init__.py
hash: b6017e6945b8288c2cf29261b947544f19ec0977bd623edeb4232ad02117dc32
symbols:
- setup
- _route_profile
- _route_readiness
- info
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-host.md 尚未写，按 docs/design/README.md 模板补）

## 概览

主机资源能力：内存、磁盘、负载这类"这台机器怎样了"的读数。

## 符号

### `setup`（function）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/__init__.py:14`

### `_route_profile`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/__init__.py:34`

### `_route_readiness`（function）— 源码第 49 行
- 职责: 按工具依赖声明对照节点探针判就绪度；缺依赖列具体缺失项，不静默放行。
- 位置: `ai_new/modules/agent_common/host/__init__.py:49`

### `info`（function）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/host/__init__.py:63`
