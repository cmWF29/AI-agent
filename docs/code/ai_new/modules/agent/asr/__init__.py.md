---
source: ai_new/modules/agent/asr/__init__.py
hash: 0af542945a06d8fb4e64b4a52b6e741105fc4fb7762cab5cbe7fea15deb6f1fb
symbols:
- setup
- _msg_tpl
- _route_transcribe
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-asr.md 尚未写，按 docs/design/README.md 模板补）

## 概览

语音识别模块：离线小模型本地转写，只服务会话输入框。

## 符号

### `setup`（function）— 源码第 10 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/asr/__init__.py:10`

### `_msg_tpl`（function）— 源码第 22 行
- 职责: 消息模板表：语音模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/asr/__init__.py:22`

### `_route_transcribe`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/asr/__init__.py:29`
