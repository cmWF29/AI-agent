---
source: ai_new/modules/agent_test/private/_winlink.py
hash: cba9b2d0f3ab6e015b2893bfa0f94160f895bcafa5678529f62e9e656b77f7b9
symbols:
- make_dir_link
- remove_dir_link
generated: gen_docs.py v1
updated_at: '2026-12-01T16:26:25'
---

# _winlink.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

测试夹具：跨平台目录链接。

## 符号

### `make_dir_link`（function）— 源码第 12 行
- 职责: 在 ``link`` 位置建一个指向 ``target`` 的目录链接。
- 位置: `ai_new/modules/agent_test/private/_winlink.py:12`

### `remove_dir_link`（function）— 源码第 22 行
- 职责: 删除目录链接本身，不碰链接目标；缺失时静默返回。
- 位置: `ai_new/modules/agent_test/private/_winlink.py:22`
