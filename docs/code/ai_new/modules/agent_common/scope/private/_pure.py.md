---
source: ai_new/modules/agent_common/scope/private/_pure.py
hash: 4b24484e7d064eb34096cbb4ce71c26ac77f8d37200a377a24c127284a5caab5
symbols:
- _text
- clean
- rel
generated: gen_docs.py v1
updated_at: '2026-12-01T11:52:10'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-scope.md 尚未写，按 docs/design/README.md 模板补）

## 概览

语义范围归一：项目/工单的“层路径”收敛成纯标识，纯函数，不读盘。

## 符号

### `_text`（function）— 源码第 11 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/scope/private/_pure.py:11`

### `clean`（function）— 源码第 15 行
- 职责: 项目/工单标识归一：只剥层前缀，不改大小写（大小写由 store.id 统一）。
- 位置: `ai_new/modules/agent_common/scope/private/_pure.py:15`

### `rel`（function）— 源码第 33 行
- 职责: 路径去重：path 已带层根时剥掉，避免 base + path 拼成两层前缀。
- 位置: `ai_new/modules/agent_common/scope/private/_pure.py:33`
