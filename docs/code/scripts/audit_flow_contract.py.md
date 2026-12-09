---
source: scripts/audit_flow_contract.py
hash: 75d8b5c46aa9c33e9fcca5fe4c1e98df097856b58f55807505507878943bd6b7
symbols:
- build
- evidence_error
- _must
- audit
- main
generated: gen_docs.py v1
updated_at: '2026-12-02T09:41:23'
---

# audit_flow_contract.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

岗位状态机契约审计：一次扫全库，不靠线上撞墙再补。

## 符号

### `build`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `scripts/audit_flow_contract.py:24`

### `evidence_error`（function）— 源码第 35 行
- 职责: 必交项证据规则的问题；没有问题时回空串。
- 位置: `scripts/audit_flow_contract.py:35`

### `_must`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `scripts/audit_flow_contract.py:52`

### `audit`（function）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `scripts/audit_flow_contract.py:57`

### `main`（function）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `scripts/audit_flow_contract.py:173`
