---
source: scripts/gate_card_size.py
hash: c2988cfd8ca36d84ec1f86390218f5a97b26e36172d99dac972eaebe5e0e9a78
symbols:
- css_rules
- decl
- direct_card_selector
- main
generated: gen_docs.py v1
updated_at: '2026-11-24T00:41:30'
---

# gate_card_size.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

静态卡片尺寸门禁：同一堆叠区的卡片必须整宽同高。

## 符号

### `css_rules`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `scripts/gate_card_size.py:23`

### `decl`（function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `scripts/gate_card_size.py:28`

### `direct_card_selector`（function）— 源码第 33 行
- 职责: 选择器末端就是卡片本身，不是卡片里的头像/箭头等子元素。
- 位置: `scripts/gate_card_size.py:33`

### `main`（function）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `scripts/gate_card_size.py:39`
