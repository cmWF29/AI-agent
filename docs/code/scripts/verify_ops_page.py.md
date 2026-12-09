---
source: scripts/verify_ops_page.py
hash: a1394b15337dbb17de6ba25d07c0a037054277b20e2ff661e9187d341a15e0cb
symbols:
- rpc
- seed
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T14:25:27'
---

# verify_ops_page.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

运维页复核：桌面 1440 / 移动 390 双视口截图 + 展示断言。

## 符号

### `rpc`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `scripts/verify_ops_page.py:41`

### `seed`（function）— 源码第 50 行
- 职责: 播种两个节点 + 一个归属 + 一条备份台账（桩内存态，不落源码树）。
- 位置: `scripts/verify_ops_page.py:50`

### `main`（function）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `scripts/verify_ops_page.py:61`
