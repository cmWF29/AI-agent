---
source: scripts/gate_architecture.py
hash: 95b487f933c568b08352ce347a33cf7502480c0b513a90b3a942846b677f6515
symbols:
- main
generated: gen_docs.py v1
updated_at: '2026-12-02T13:33:59'
---

# gate_architecture.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

架构与需求契约门禁：结构性用例不进覆盖率分片，避免拖垮单测墙钟。

## 符号

### `main`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `scripts/gate_architecture.py:16`
