---
source: ai_new/modules/agent_common/http/__init__.py
hash: 315b0ed4c2713e166bb6e03f0ea46890dfd209a00f78b5751c838cd204a46b0b
symbols:
- setup
- start
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-http.md 尚未写，按 docs/design/README.md 模板补）

## 概览

HTTP 模块：路由 → api 注册表、静态资源、鉴权。无任何业务。

## 符号

### `setup`（function）— 源码第 12 行
- 职责: 装配入口：建服务、绑端口（不接请求），并预留监听与失败两个 hook 点。
- 位置: `ai_new/modules/agent_common/http/__init__.py:12`

### `start`（function）— 源码第 18 行
- 职责: 启动入口（第二段）：开始接收请求。
- 位置: `ai_new/modules/agent_common/http/__init__.py:18`
