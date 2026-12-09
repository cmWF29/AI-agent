---
source: ai_new/modules/agent/asr/private/_engine.py
hash: b28feea7feb1c1f37c1bc83627c48993e5e3c1e813506e2ac615ac67818d31c5
symbols:
- _model_dir
- _load_model
- _decode_json
- chunk_size
- transcribe
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _engine.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-asr.md 尚未写，按 docs/design/README.md 模板补）

## 概览

ASR 引擎适配：懒加载离线小模型，把 WAV(PCM) 识别成文本。

## 符号

### `_model_dir`（function）— 源码第 12 行
- 职责: 本模块 data/models/cn 目录（数据跟着模块走）。
- 位置: `ai_new/modules/agent/asr/private/_engine.py:12`

### `_load_model`（function）— 源码第 18 行
- 职责: 懒加载并缓存 vosk 模型；缺包/缺模型返结构化错误，不抛到路由外。
- 位置: `ai_new/modules/agent/asr/private/_engine.py:18`

### `_decode_json`（function）— 源码第 40 行
- 职责: 识别器结果是 JSON 文本，解析归 codec。
- 位置: `ai_new/modules/agent/asr/private/_engine.py:40`

### `chunk_size`（function）— 源码第 48 行
- 职责: 识别器每次喂入的采样点数：必须是正整数，否则明确失败而不是死循环。
- 位置: `ai_new/modules/agent/asr/private/_engine.py:48`

### `transcribe`（function）— 源码第 63 行
- 职责: WAV(PCM) 字节 → 识别文本。返回 {ok, text} 或结构化错误。
- 位置: `ai_new/modules/agent/asr/private/_engine.py:63`
