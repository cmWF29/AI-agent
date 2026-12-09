---
source: scripts/verify_pages.py
hash: 732d6c2f9e45646dad90761b33d6323e29b433edd6ff4c44dac7509317e3da74
symbols:
- new_page
- api
- fixture
- sample_params
- page_check
- form_check
- main
generated: gen_docs.py v1
updated_at: '2026-11-24T15:25:51'
---

# verify_pages.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

全量页面 ST：每个已声明视图可达、每个弹窗表单可渲染。

## 符号

### `new_page`（function）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `scripts/verify_pages.py:14`

### `api`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `scripts/verify_pages.py:23`

### `fixture`（function）— 源码第 27 行
- 职责: 只造项目，不拉会话：详情页参数取自现有数据，避免页面巡检制造后台负载。
- 位置: `scripts/verify_pages.py:27`

### `sample_params`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `scripts/verify_pages.py:41`

### `page_check`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `scripts/verify_pages.py:72`

### `form_check`（function）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `scripts/verify_pages.py:92`

### `main`（function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `scripts/verify_pages.py:108`
