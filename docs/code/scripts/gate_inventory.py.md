---
source: scripts/gate_inventory.py
hash: b0a266b31917facc28a9d3db835b570126a6a0cabddcc4d929d85215f3029854
symbols:
- _sig_payload
- source_sig
- problems
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gate_inventory.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

可点实例清单门禁：清单里的每一条都必须能点、能定位、有自己的状态机、有明确去向。

## 符号

### `_sig_payload`（function）— 源码第 19 行
- 职责: 签名只取"决定可点 DOM"的部分：视图需求取 view 段，其余源码整文件。
- 位置: `scripts/gate_inventory.py:19`

### `source_sig`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `scripts/gate_inventory.py:32`

### `problems`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `scripts/gate_inventory.py:44`

### `main`（function）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `scripts/gate_inventory.py:103`
