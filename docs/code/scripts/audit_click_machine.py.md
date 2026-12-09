---
source: scripts/audit_click_machine.py
hash: 3bc6d597e79fcfa02bce2d7df02d6c7dfd6e394ca985b1403de29d371e6b6e54
symbols:
- selector_of
- login
- audit_modal
- audit_view
- real_behaviour
- audit_synthetic
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# audit_click_machine.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

全量点击审计：把页面上每一类可点控件真点一遍，逐次断言门禁与状态迁移。

## 符号

### `selector_of`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `scripts/audit_click_machine.py:23`

### `login`（function）— 源码第 31 行
- 职责: 取 token：走 demand_engine.run 的 auth-login 需求，与网页用的是同一条链路。
- 位置: `scripts/audit_click_machine.py:31`

### `audit_modal`（function）— 源码第 51 行
- 职责: 弹窗三入口：在 idle 必须被拒，在 modal 必须放行。
- 位置: `scripts/audit_click_machine.py:51`

### `audit_view`（function）— 源码第 67 行
- 职责: （无 docstring）
- 位置: `scripts/audit_click_machine.py:67`

### `real_behaviour`（function）— 源码第 105 行
- 职责: 非审计模式验真:堆叠展开/收起、折叠展开、气泡开合 —— 这些不取数、无副作用。
- 位置: `scripts/audit_click_machine.py:105`

### `audit_synthetic`（function）— 源码第 131 行
- 职责: 没有真实实例的种类：在审计页注入一个同属性按钮，点它验门禁与迁移链路。
- 位置: `scripts/audit_click_machine.py:131`

### `main`（function）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `scripts/audit_click_machine.py:159`
