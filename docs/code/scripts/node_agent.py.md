---
source: scripts/node_agent.py
hash: 037525f9997ff5d9e2273d31abc2880f3c8e795c2d980c6bc2b5feb73adbb161
symbols:
- host_capacity
- host_load
- log_message
- _json
- do_GET
- do_POST
- main
generated: gen_docs.py v1
updated_at: '2026-12-04T22:57:34'
---

# node_agent.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

常驻执行节点进程：真实监听端口、上报真实宿主容量、接收并执行真实作业。

## 符号

### `host_capacity`（function）— 源码第 31 行
- 职责: 读宿主真实容量：CPU 核数、物理内存、工作目录所在盘余量。
- 位置: `scripts/node_agent.py:31`

### `host_load`（function）— 源码第 52 行
- 职责: 读宿主真实负载采样（1 分钟均值），附当前在跑作业数。
- 位置: `scripts/node_agent.py:52`

### `log_message`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `scripts/node_agent.py:66`

### `_json`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `scripts/node_agent.py:69`

### `do_GET`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `scripts/node_agent.py:77`

### `do_POST`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `scripts/node_agent.py:90`

### `main`（function）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `scripts/node_agent.py:135`
