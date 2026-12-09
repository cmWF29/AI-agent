---
source: scripts/verify_controls.py
hash: 791dfc63252236e581d0ad32acfbdf70cb9ecd739e755c285906f4be81cf43b7
symbols:
- log
- load_kinds
- read_controls
- click_one
- sample
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T00:25:47'
---

# verify_controls.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

前端状态机真实点击门禁：对每个页面上的安全控件做一次真实 DOM 点击。

## 符号

### `log`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `scripts/verify_controls.py:41`

### `load_kinds`（function）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `scripts/verify_controls.py:45`

### `read_controls`（function）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `scripts/verify_controls.py:50`

### `click_one`（function）— 源码第 59 行
- 职责: 按控件 id + 同 id 的第几个实例点击；每点完都回原页，避免前一次展开/重排把后一次索引带偏。
- 位置: `scripts/verify_controls.py:59`

### `sample`（function）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `scripts/verify_controls.py:73`

### `main`（function）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `scripts/verify_controls.py:90`
