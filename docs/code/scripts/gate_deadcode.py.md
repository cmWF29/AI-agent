---
source: scripts/gate_deadcode.py
hash: 388b16667ebc2da44b59c1600541146b1097a58741fee4a4535bc05ff0b1a4bc
symbols:
- _load_yaml
- _session_tool_names
- scan
- problems
- format_problem
- probe_frontend
- _free_port
- _wait_live
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gate_deadcode.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

死代码静态扫描门禁：定义后从未被引用/调用的函数、方法、未使用 import、孤儿注册路由/工具。

## 符号

### `_load_yaml`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `scripts/gate_deadcode.py:35`

### `_session_tool_names`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `scripts/gate_deadcode.py:41`

### `scan`（function）— 源码第 51 行
- 职责: 跑全仓扫描，返回 {problems, stats, tiers}。
- 位置: `scripts/gate_deadcode.py:51`

### `problems`（function）— 源码第 172 行
- 职责: 兼容既有门禁约定：返回格式化后的命中条目字符串列表。
- 位置: `scripts/gate_deadcode.py:172`

### `format_problem`（function）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `scripts/gate_deadcode.py:177`

### `probe_frontend`（function）— 源码第 184 行
- 职责: 起桩 + 浏览器真实渲染取页面控件绑定；失败返回降级说明。
- 位置: `scripts/gate_deadcode.py:184`

### `_free_port`（function）— 源码第 241 行
- 职责: （无 docstring）
- 位置: `scripts/gate_deadcode.py:241`

### `_wait_live`（function）— 源码第 248 行
- 职责: （无 docstring）
- 位置: `scripts/gate_deadcode.py:248`

### `main`（function）— 源码第 265 行
- 职责: （无 docstring）
- 位置: `scripts/gate_deadcode.py:265`
