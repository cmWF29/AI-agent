---
source: ai_new/modules/agent_common/archive/private/_policy.py
hash: 37884255d80169202c3448bcf16e887ec1fd89a25158f1edefbd4c5626b7056e
symbols:
- age_seconds
- evaluate
- is_skipped
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _policy.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

冷热分层判定纯函数：不碰盘、不取时间、不带默认业务数据。

## 符号

### `age_seconds`（function）— 源码第 14 行
- 职责: 文件年龄（秒）；时间由外部（clock）给，本函数不自带表。
- 位置: `ai_new/modules/agent_common/archive/private/_policy.py:14`

### `evaluate`（function）— 源码第 19 行
- 职责: 按阈值评估单条候选。
- 位置: `ai_new/modules/agent_common/archive/private/_policy.py:19`

### `is_skipped`（function）— 源码第 63 行
- 职责: 清单 / 元数据文件跳过压缩；目录与后缀由扫描层判断。
- 位置: `ai_new/modules/agent_common/archive/private/_policy.py:63`
