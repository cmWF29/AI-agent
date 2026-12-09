---
source: ai_new/modules/agent/cloud/private/_archive.py
hash: adaa26e9a035202e4c0d5bdef669bc795c4808b38a639ea370902a62de216f49
symbols:
- list_archived
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _archive.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

archive 只读接缝：清单真源 = archive 压缩索引 + store 路径。

## 符号

### `list_archived`（function）— 源码第 17 行
- 职责: 读 archive 索引只读面；返回 ``{rows, seam}``。
- 位置: `ai_new/modules/agent/cloud/private/_archive.py:17`
