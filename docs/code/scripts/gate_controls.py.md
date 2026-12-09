---
source: scripts/gate_controls.py
hash: 9aa9f50e11a1363812c3b610b1af7ea86cb1bc186602a53792d065d72876fb25
symbols:
- ctl_slug
- ctl_of
- page_controls
- spec_controls
- shell_controls
- problems
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gate_controls.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

控件状态机门禁：页面上的每个按钮都必须在 console.yaml 的 controls 里登记。

## 符号

### `ctl_slug`（function）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `scripts/gate_controls.py:18`

### `ctl_of`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `scripts/gate_controls.py:23`

### `page_controls`（function）— 源码第 30 行
- 职责: 页面实际声明的控件：{(id): {"label":..., "where": [...]}}
- 位置: `scripts/gate_controls.py:30`

### `spec_controls`（function）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `scripts/gate_controls.py:57`

### `shell_controls`（function）— 源码第 63 行
- 职责: 外壳控件（侧栏三条杠/遮罩/宽屏收展）不是页面按钮，但同样要在状态机里登记。
- 位置: `scripts/gate_controls.py:63`

### `problems`（function）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `scripts/gate_controls.py:71`

### `main`（function）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `scripts/gate_controls.py:98`
