---
source: ai_new/modules/agent_common/api/private/_errors.py
hash: 54fbbb873f7e9befc4e416f644a9f98bb944a724aed45faf7d008dae59c29a22
symbols:
- __init__
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _errors.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

统一错误类型。由 api 模块装配到 ctx.ApiError，http 模块负责转成 JSON 响应。

## 符号

### `__init__`（method）— 源码第 12 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_errors.py:12`
