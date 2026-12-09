---
source: scripts/verify_ui.py
hash: 92ab87a54138181b0c5e4f2eec41cc4bd2cda7d58d55bd96ba81fa45c46eda03
symbols:
- check
- settle_view
- open_view
- ensure_active_project
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# verify_ui.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

控制台 UI 回归：把临时排查脚本固化成可重复的一条命令。

## 符号

### `check`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `scripts/verify_ui.py:29`

### `settle_view`（function）— 源码第 38 行
- 职责: 等视图内容落盘：外壳脚本异步取数后才渲染卡片/会话/表格；
- 位置: `scripts/verify_ui.py:38`

### `open_view`（function）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `scripts/verify_ui.py:56`

### `ensure_active_project`（function）— 源码第 61 行
- 职责: 列表版式断言需要一行真实项目；空数据根上先走产品自己的建项目/建工单需求补数据。
- 位置: `scripts/verify_ui.py:61`

### `main`（function）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `scripts/verify_ui.py:84`
