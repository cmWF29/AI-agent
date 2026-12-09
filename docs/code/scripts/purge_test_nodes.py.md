---
source: scripts/purge_test_nodes.py
hash: 51a12e5e8ca674f7d18ce84baf1c1736218db4f93c6cc7cc1920ba3593484414
symbols:
- purge
- main
generated: gen_docs.py v1
updated_at: '2026-12-04T22:57:34'
---

# purge_test_nodes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

清理 e2e 压测残留节点与归属：只删 e2e-node-* 及其租约/备份/迁移记录。

## 符号

### `purge`（function）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `scripts/purge_test_nodes.py:20`

### `main`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `scripts/purge_test_nodes.py:52`
