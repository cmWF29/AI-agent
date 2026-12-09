---
source: ai_new/modules/agent/asr/private/_pure.py
hash: d00ef617439db9a0d96468743b180833dd3b405eb4379280104c77df4200d8ef
symbols:
- validate
- present
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-asr.md 尚未写，按 docs/design/README.md 模板补）

## 概览

ASR 纯函数：入参校验与结果成形。不碰盘、不取时钟、不加载模型。

## 符号

### `validate`（function）— 源码第 5 行
- 职责: 校验音频字节非空。音频解码与识别在引擎层，这里只守住类型与空输入。
- 位置: `ai_new/modules/agent/asr/private/_pure.py:5`

### `present`（function）— 源码第 19 行
- 职责: 识别文本成形：空文本报未听清，否则返正文与字数。分支在模块内部。
- 位置: `ai_new/modules/agent/asr/private/_pure.py:19`
