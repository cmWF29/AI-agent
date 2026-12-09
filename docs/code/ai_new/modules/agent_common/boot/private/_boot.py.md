---
source: ai_new/modules/agent_common/boot/private/_boot.py
hash: b84d8f8c4040ea4180214b718559065b44e8fc8f46aa4b70b10a6193757403cb
symbols:
- _profile
- _start_demands
- _demands_dir
- _plan
- _build
- parse_workers
- banner
- main
- _await_serve
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _boot.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-boot.md 尚未写，按 docs/design/README.md 模板补）

## 概览

组合根：扫描装配依赖图，动态加载并按 DAG 装配所有模块。

## 符号

### `_profile`（function）— 源码第 34 行
- 职责: 装配用哪些模块组：读 data/profiles.yaml，不写在代码里。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:34`

### `_start_demands`（function）— 源码第 49 行
- 职责: 启动期要跑的需求写在数据里；组合根只按名字触发，不内置任何业务链。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:49`

### `_demands_dir`（function）— 源码第 61 行
- 职责: 需求数据在 demand_engine 模块自己的 data 下；扫描器用它算需求接线图。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:61`

### `_plan`（function）— 源码第 68 行
- 职责: 扫描装配 DAG，返回计划（roots / order / edges / reasons / warnings / hooks / packages）。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:68`

### `_build`（function）— 源码第 73 行
- 职责: 按扫描出来的顺序装配所有模块，返回已装配模块名列表。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:73`

### `parse_workers`（function）— 源码第 129 行
- 职责: ``--workers N`` / ``--workers=N``：显式声明会话并发，非法值直接报错。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:129`

### `banner`（function）— 源码第 164 行
- 职责: 启动横幅：把进程模型、装配结果、监听面一次说清，别让运维猜。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:164`

### `main`（function）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:195`

### `_await_serve`（function）— 源码第 228 行
- 职责: 常驻模式：装配完成后主线程驻留，直到收到终止信号。
- 位置: `ai_new/modules/agent_common/boot/private/_boot.py:228`
